from __future__ import annotations

from .models import WikiPage


class WikiCompiler:
    async def compile_page(self, page: WikiPage) -> WikiPage:
        return page

