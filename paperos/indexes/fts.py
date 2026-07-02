from __future__ import annotations


class SQLiteFTSIndex:
    def __init__(self, repository):
        self.repository = repository

    async def search(self, query: str, *, paper_id: str | None = None, limit: int = 20):
        return await self.repository.search_chunks_fts(query, paper_id=paper_id, limit=limit)

