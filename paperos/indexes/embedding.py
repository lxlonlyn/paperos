from __future__ import annotations

import hashlib


def embedding_profile(provider_id: str, dim: int) -> str:
    return f"{provider_id or 'embedding'}:dim{int(dim)}"


def text_content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

