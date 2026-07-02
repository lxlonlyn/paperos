from __future__ import annotations

from ..storage.models import PaperRecordDraft


class PaperIdentityService:
    def __init__(self, repository):
        self.repository = repository

    async def find_existing_paper_id(self, draft: PaperRecordDraft) -> str | None:
        return await self.repository.find_paper_id_for_draft(draft)

    async def upsert_paper(self, draft: PaperRecordDraft, **kwargs) -> str:
        return await self.repository.upsert_paper(draft, **kwargs)

