from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MemoryGraphStore:
    """In-memory GraphStore for unit tests and offline development."""

    def __init__(self):
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.mentions: list[dict[str, Any]] = []
        self.connected = False

    async def connect(self) -> None:
        self.connected = True

    async def close(self) -> None:
        self.connected = False

    async def ensure_schema(self) -> None:
        return None

    async def upsert_node(
        self,
        *,
        node_id: str,
        labels: Sequence[str],
        properties: Mapping[str, Any],
    ) -> None:
        now = _now()
        existing = self.nodes.get(node_id, {})
        merged = {
            **existing,
            **dict(properties),
            "id": node_id,
            "labels": sorted(set(existing.get("labels", [])) | set(labels)),
            "created_at": existing.get("created_at", properties.get("created_at", now)),
            "updated_at": now,
        }
        self.nodes[node_id] = merged

    async def upsert_edge(
        self,
        *,
        src_id: str,
        dst_id: str,
        rel_type: str,
        properties: Mapping[str, Any],
    ) -> None:
        key = (src_id, dst_id, rel_type)
        now = _now()
        existing = self.edges.get(key, {})
        self.edges[key] = {
            **existing,
            **dict(properties),
            "src_id": src_id,
            "dst_id": dst_id,
            "rel_type": rel_type,
            "created_at": existing.get("created_at", properties.get("created_at", now)),
            "updated_at": now,
        }

    async def add_mention(
        self,
        *,
        node_id: str,
        paper_id: str | None,
        chunk_id: str | None,
        parser_run_id: str | None,
        mention_text: str,
        confidence: float,
        properties: Mapping[str, Any] | None = None,
    ) -> None:
        self.mentions.append(
            {
                "node_id": node_id,
                "paper_id": paper_id,
                "chunk_id": chunk_id,
                "parser_run_id": parser_run_id,
                "mention_text": mention_text,
                "confidence": float(confidence),
                "created_at": _now(),
                **dict(properties or {}),
            }
        )

    async def get_node(self, node_id: str) -> dict[str, Any] | None:
        node = self.nodes.get(node_id)
        return dict(node) if node else None

    async def neighbors(
        self,
        *,
        node_id: str,
        rel_types: Sequence[str] | None = None,
        direction: str = "both",
        depth: int = 1,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        rel_type_set = set(rel_types or [])
        seen = {node_id}
        queue: deque[tuple[str, int]] = deque([(node_id, 0)])
        out: list[dict[str, Any]] = []
        while queue and len(out) < limit:
            current, current_depth = queue.popleft()
            if current_depth >= max(1, depth):
                continue
            for edge in self.edges.values():
                if rel_type_set and edge["rel_type"] not in rel_type_set:
                    continue
                next_id: str | None = None
                if direction in {"out", "both"} and edge["src_id"] == current:
                    next_id = edge["dst_id"]
                elif direction in {"in", "both"} and edge["dst_id"] == current:
                    next_id = edge["src_id"]
                if not next_id or next_id in seen:
                    continue
                seen.add(next_id)
                node = self.nodes.get(next_id, {"id": next_id, "labels": []})
                out.append({"node": dict(node), "edge": dict(edge), "depth": current_depth + 1})
                queue.append((next_id, current_depth + 1))
                if len(out) >= limit:
                    break
        return out

    async def search_nodes(
        self,
        *,
        query: str,
        labels: Sequence[str] | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        needle = query.lower().strip()
        label_set = set(labels or [])
        out: list[dict[str, Any]] = []
        for node in self.nodes.values():
            if label_set and not (label_set & set(node.get("labels", []))):
                continue
            haystack = " ".join(str(v) for v in node.values()).lower()
            if needle in haystack:
                out.append(dict(node))
                if len(out) >= limit:
                    break
        return out

    async def expand_from_chunks(
        self,
        *,
        chunk_ids: Sequence[str],
        depth: int = 1,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for chunk_id in chunk_ids:
            node_id = chunk_id if chunk_id.startswith("chunk:") else f"chunk:{chunk_id}"
            for item in await self.neighbors(node_id=node_id, depth=depth, limit=limit):
                node = item["node"]
                if node["id"] in seen:
                    continue
                seen.add(node["id"])
                out.append(item)
                if len(out) >= limit:
                    return out
        return out

