from __future__ import annotations

from typing import Any, Mapping, Sequence

from .schema import NEO4J_SCHEMA_STATEMENTS


class Neo4jGraphStore:
    def __init__(
        self,
        uri: str,
        username: str,
        password: str,
        database: str = "neo4j",
        *,
        max_connection_lifetime: int | None = None,
        connection_timeout: int | None = None,
    ):
        self.uri = uri
        self.username = username
        self.password = password
        self.database = database
        self.max_connection_lifetime = max_connection_lifetime
        self.connection_timeout = connection_timeout
        self._driver = None

    async def connect(self) -> None:
        try:
            from neo4j import AsyncGraphDatabase  # type: ignore
        except Exception as exc:
            raise RuntimeError("Neo4jGraphStore requires the 'neo4j' package") from exc
        kwargs: dict[str, Any] = {}
        if self.max_connection_lifetime is not None:
            kwargs["max_connection_lifetime"] = self.max_connection_lifetime
        if self.connection_timeout is not None:
            kwargs["connection_timeout"] = self.connection_timeout
        self._driver = AsyncGraphDatabase.driver(
            self.uri,
            auth=(self.username, self.password),
            **kwargs,
        )
        await self._driver.verify_connectivity()

    async def close(self) -> None:
        if self._driver is not None:
            await self._driver.close()
            self._driver = None

    async def ensure_schema(self) -> None:
        async with self._session() as session:
            for statement in NEO4J_SCHEMA_STATEMENTS:
                await session.run(statement)

    async def upsert_node(
        self,
        *,
        node_id: str,
        labels: Sequence[str],
        properties: Mapping[str, Any],
    ) -> None:
        labels_sql = _labels(labels)
        query = (
            f"MERGE (n:GraphNode{labels_sql} {{id: $id}}) "
            "SET n += $properties, n.updated_at = datetime(), "
            "n.created_at = coalesce(n.created_at, datetime())"
        )
        async with self._session() as session:
            await session.run(query, id=node_id, properties=dict(properties))

    async def upsert_edge(
        self,
        *,
        src_id: str,
        dst_id: str,
        rel_type: str,
        properties: Mapping[str, Any],
    ) -> None:
        query = (
            "MERGE (src:GraphNode {id: $src_id}) "
            "MERGE (dst:GraphNode {id: $dst_id}) "
            f"MERGE (src)-[r:{_rel_type(rel_type)}]->(dst) "
            "SET r += $properties, r.updated_at = datetime(), "
            "r.created_at = coalesce(r.created_at, datetime())"
        )
        async with self._session() as session:
            await session.run(query, src_id=src_id, dst_id=dst_id, properties=dict(properties))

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
        mention_id = f"mention:{node_id}:{paper_id or ''}:{chunk_id or ''}:{abs(hash(mention_text))}"
        props = {
            "id": mention_id,
            "paper_id": paper_id,
            "chunk_id": chunk_id,
            "parser_run_id": parser_run_id,
            "mention_text": mention_text,
            "confidence": float(confidence),
            **dict(properties or {}),
        }
        query = (
            "MERGE (n:GraphNode {id: $node_id}) "
            "MERGE (m:Mention {id: $mention_id}) "
            "SET m += $properties, m.updated_at = datetime(), "
            "m.created_at = coalesce(m.created_at, datetime()) "
            "MERGE (m)-[:MENTIONS_NODE]->(n)"
        )
        async with self._session() as session:
            await session.run(query, node_id=node_id, mention_id=mention_id, properties=props)

    async def get_node(self, node_id: str) -> dict[str, Any] | None:
        async with self._session() as session:
            result = await session.run("MATCH (n {id: $id}) RETURN n, labels(n) AS labels LIMIT 1", id=node_id)
            row = await result.single()
        if row is None:
            return None
        data = dict(row["n"])
        data["labels"] = list(row["labels"])
        return data

    async def neighbors(
        self,
        *,
        node_id: str,
        rel_types: Sequence[str] | None = None,
        direction: str = "both",
        depth: int = 1,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        rel_filter = "" if not rel_types else "WHERE type(r) IN $rel_types"
        if direction == "out":
            pattern = f"(n)-[r*1..{max(1, depth)}]->(m)"
        elif direction == "in":
            pattern = f"(n)<-[r*1..{max(1, depth)}]-(m)"
        else:
            pattern = f"(n)-[r*1..{max(1, depth)}]-(m)"
        query = (
            f"MATCH (n {{id: $id}}) MATCH p={pattern} "
            "UNWIND relationships(p) AS r "
            f"{rel_filter} "
            "RETURN DISTINCT m AS node, labels(m) AS labels, type(r) AS rel_type, length(p) AS depth "
            "LIMIT $limit"
        )
        async with self._session() as session:
            result = await session.run(
                query,
                id=node_id,
                rel_types=list(rel_types or []),
                limit=int(limit),
            )
            rows = await result.data()
        return [
            {"node": {**dict(row["node"]), "labels": list(row["labels"])}, "rel_type": row["rel_type"], "depth": row["depth"]}
            for row in rows
        ]

    async def search_nodes(
        self,
        *,
        query: str,
        labels: Sequence[str] | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        label_filter = "" if not labels else "AND any(label IN labels(n) WHERE label IN $labels)"
        cypher = (
            "MATCH (n) WHERE "
            "(toLower(coalesce(n.canonical_name, '')) CONTAINS toLower($query) "
            "OR toLower(coalesce(n.display_name, '')) CONTAINS toLower($query) "
            "OR toLower(coalesce(n.title, '')) CONTAINS toLower($query)) "
            f"{label_filter} RETURN n, labels(n) AS labels LIMIT $limit"
        )
        async with self._session() as session:
            result = await session.run(cypher, query=query, labels=list(labels or []), limit=int(limit))
            rows = await result.data()
        return [{**dict(row["n"]), "labels": list(row["labels"])} for row in rows]

    async def expand_from_chunks(
        self,
        *,
        chunk_ids: Sequence[str],
        depth: int = 1,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for chunk_id in chunk_ids:
            node_id = chunk_id if chunk_id.startswith("chunk:") else f"chunk:{chunk_id}"
            out.extend(await self.neighbors(node_id=node_id, depth=depth, limit=limit - len(out)))
            if len(out) >= limit:
                break
        return out

    def _session(self):
        if self._driver is None:
            raise RuntimeError("Neo4jGraphStore is not connected")
        return self._driver.session(database=self.database)


def _labels(labels: Sequence[str]) -> str:
    safe = [label for label in labels if label.replace("_", "").isalnum()]
    return "".join(f":{label}" for label in safe)


def _rel_type(rel_type: str) -> str:
    if not rel_type.replace("_", "").isalnum():
        raise ValueError(f"Invalid relationship type: {rel_type!r}")
    return rel_type.upper()

