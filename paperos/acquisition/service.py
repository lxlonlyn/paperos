from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..config import PaperOSConfig
from .acquire.verifier import FulltextVerifier
from .models import (
    FulltextLocation,
    HypothesisKind,
    PaperCandidate,
    PaperSearchResult,
    SearchContext,
)
from .query.fallback import fallback_analyze


class AcquisitionService:
    """Python-runtime acquisition facade.

    Acquisition owns outside-world discovery and PDF verification. It is kept
    independent from the legacy `paperos.search` package so runtime workflows
    keep working after that compatibility package is removed.
    """

    def __init__(
        self,
        *,
        cfg: PaperOSConfig,
        tmp_dir: Path,
        llm_provider: Any | None = None,
    ):
        self.cfg = cfg
        self.tmp_dir = Path(tmp_dir)
        self.llm_provider = llm_provider
        self.verifier = FulltextVerifier(cfg.search_policy, self.tmp_dir)

    async def discover_papers(
        self,
        query: str,
        *,
        need_fulltext: bool = True,
        context: SearchContext | None = None,
    ) -> PaperSearchResult:
        plan = fallback_analyze(query, context=context)
        plan.need_fulltext = need_fulltext
        candidates = self._candidates_from_plan(plan)
        if need_fulltext:
            for candidate in candidates:
                for idx, loc in enumerate(candidate.fulltext_locations):
                    candidate.fulltext_locations[idx] = await self.verifier.verify(loc, candidate)
        selected = self._select_candidates(candidates, limit=plan.final_limit)
        status = "ok" if selected else ("no_fulltext" if candidates else "not_found")
        message = "" if selected else "No importable candidate was discovered by the standalone acquisition service."
        return PaperSearchResult(
            status=status,
            message=message,
            plan=plan,
            candidates=candidates,
            selected=selected,
        )

    async def aclose(self) -> None:
        await self.verifier.aclose()

    def _candidates_from_plan(self, plan) -> list[PaperCandidate]:
        candidates: list[PaperCandidate] = []
        seen: set[str] = set()
        for hypothesis in plan.hypotheses:
            candidate: PaperCandidate | None = None
            if hypothesis.kind == HypothesisKind.ARXIV and hypothesis.arxiv_id:
                candidate = self._candidate_from_arxiv(hypothesis)
            elif hypothesis.kind == HypothesisKind.DOI and hypothesis.doi:
                candidate = self._candidate_from_doi(hypothesis)
            elif hypothesis.kind == HypothesisKind.URL and hypothesis.url:
                candidate = self._candidate_from_url(hypothesis)
            elif hypothesis.title:
                candidate = PaperCandidate(
                    title=hypothesis.title,
                    authors=list(hypothesis.authors),
                    year=hypothesis.year,
                    venue=hypothesis.venue,
                    source="acquisition:fallback",
                    score=hypothesis.confidence,
                    score_reason=hypothesis.note or "fallback title hypothesis",
                    raw={"hypothesis_kind": hypothesis.kind.value},
                )
            if candidate is None:
                continue
            key = (candidate.doi or candidate.arxiv_id or candidate.landing_url or candidate.title).casefold()
            if key in seen:
                continue
            seen.add(key)
            candidates.append(candidate)
        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates[: max(1, int(plan.max_candidates or 20))]

    def _candidate_from_arxiv(self, hypothesis) -> PaperCandidate:
        arxiv_id = str(hypothesis.arxiv_id).removeprefix("arXiv:").removeprefix("arxiv:")
        landing = f"https://arxiv.org/abs/{arxiv_id}"
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        return PaperCandidate(
            title=hypothesis.title or f"arXiv:{arxiv_id}",
            authors=list(hypothesis.authors),
            year=hypothesis.year,
            venue=hypothesis.venue,
            arxiv_id=arxiv_id,
            landing_url=landing,
            download_url=pdf_url,
            fulltext_locations=[
                FulltextLocation(
                    url=pdf_url,
                    source="arxiv",
                    host_type="repository",
                    confidence=0.95,
                    reason="derived from arXiv identifier",
                )
            ],
            source="acquisition:arxiv",
            score=hypothesis.confidence,
            score_reason="identifier match",
            raw={"hypothesis_kind": hypothesis.kind.value},
        )

    def _candidate_from_doi(self, hypothesis) -> PaperCandidate:
        doi = str(hypothesis.doi).strip()
        return PaperCandidate(
            title=hypothesis.title or doi,
            authors=list(hypothesis.authors),
            year=hypothesis.year,
            venue=hypothesis.venue,
            doi=doi,
            landing_url=f"https://doi.org/{doi}",
            source="acquisition:doi",
            score=hypothesis.confidence,
            score_reason="identifier match",
            raw={"hypothesis_kind": hypothesis.kind.value},
        )

    def _candidate_from_url(self, hypothesis) -> PaperCandidate:
        url = str(hypothesis.url).strip()
        parsed = urlparse(url)
        is_pdf = parsed.path.lower().endswith(".pdf")
        return PaperCandidate(
            title=hypothesis.title or parsed.path.rsplit("/", 1)[-1] or parsed.netloc or url,
            authors=list(hypothesis.authors),
            year=hypothesis.year,
            venue=hypothesis.venue,
            landing_url=url,
            download_url=url if is_pdf else None,
            fulltext_locations=[
                FulltextLocation(
                    url=url,
                    source="direct_url",
                    confidence=0.85,
                    reason="query URL points to a PDF",
                )
            ]
            if is_pdf
            else [],
            source="acquisition:url",
            score=hypothesis.confidence,
            score_reason="URL hypothesis",
            raw={"hypothesis_kind": hypothesis.kind.value},
        )

    def _select_candidates(self, candidates: list[PaperCandidate], *, limit: int) -> list[PaperCandidate]:
        importable = [
            candidate
            for candidate in candidates
            if candidate.best_verified_pdf() or not candidate.fulltext_locations
        ]
        return importable[: max(1, int(limit or 1))]
