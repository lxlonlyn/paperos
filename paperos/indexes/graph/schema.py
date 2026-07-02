from __future__ import annotations

NEO4J_SCHEMA_STATEMENTS = [
    "CREATE CONSTRAINT paper_id_unique IF NOT EXISTS FOR (p:Paper) REQUIRE p.id IS UNIQUE",
    "CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS FOR (c:Chunk) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT author_id_unique IF NOT EXISTS FOR (a:Author) REQUIRE a.id IS UNIQUE",
    "CREATE CONSTRAINT venue_id_unique IF NOT EXISTS FOR (v:Venue) REQUIRE v.id IS UNIQUE",
    "CREATE CONSTRAINT method_id_unique IF NOT EXISTS FOR (m:Method) REQUIRE m.id IS UNIQUE",
    "CREATE CONSTRAINT problem_id_unique IF NOT EXISTS FOR (p:Problem) REQUIRE p.id IS UNIQUE",
    "CREATE CONSTRAINT concept_id_unique IF NOT EXISTS FOR (c:Concept) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT claim_id_unique IF NOT EXISTS FOR (c:Claim) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT wiki_page_id_unique IF NOT EXISTS FOR (w:WikiPage) REQUIRE w.id IS UNIQUE",
    "CREATE INDEX paper_title_index IF NOT EXISTS FOR (p:Paper) ON (p.canonical_title)",
    "CREATE INDEX chunk_paper_index IF NOT EXISTS FOR (c:Chunk) ON (c.paper_id)",
    "CREATE INDEX concept_name_index IF NOT EXISTS FOR (c:Concept) ON (c.canonical_name)",
]

