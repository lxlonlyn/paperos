from __future__ import annotations


class CatalogSearchService:
    def __init__(self, repository):
        self.repository = repository

    async def by_identifier(self, *, doi: str | None = None, arxiv_id: str | None = None):
        return await self.repository.find_by_identifier(doi=doi, arxiv_id=arxiv_id)

    async def by_title(self, title: str, *, limit: int = 10):
        return await self.repository.search_by_title(title, limit=limit)

