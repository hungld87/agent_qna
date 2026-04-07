import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# Important: local folder name is "mcp", which can shadow the official "mcp"
# package used by FastMCP. Import FastMCP before adding this src root to sys.path.
THIS_FILE = Path(__file__).resolve()
SRC_ROOT = THIS_FILE.parents[1]
GRAPH_RAG_ROOT = THIS_FILE.parents[2]

if str(SRC_ROOT) in sys.path:
    sys.path.remove(str(SRC_ROOT))

from fastmcp import FastMCP

if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from graph_rag.config import get_settings
from graph_rag.embedding import E5Embedder
from graph_rag.query import answer_question
from graph_rag.stores.neo4j_store import Neo4jStore
from graph_rag.stores.qdrant_store import QdrantStore

# Load graph_rag/.env to ensure standalone MCP runtime gets correct DB/model credentials.
load_dotenv(dotenv_path=GRAPH_RAG_ROOT / ".env", override=False)
load_dotenv(override=False)

mcp = FastMCP("graph-rag-kg")


def _hit_to_dict(hit: Any) -> dict[str, Any]:
    payload = getattr(hit, "payload", None) or {}
    return {
        "id": str(getattr(hit, "id", "")),
        "score": float(getattr(hit, "score", 0.0) or 0.0),
        "payload": payload,
    }


def _resolve_entity_ids_by_names(neo4j: Neo4jStore, names: list[str], limit: int = 30) -> list[str]:
    if not names:
        return []

    query = """
    MATCH (e:Entity)
    WHERE any(name IN $names WHERE toLower(e.name) CONTAINS toLower(name))
    RETURN DISTINCT e.id AS id
    LIMIT $limit
    """
    with neo4j.driver.session() as session:
        records = session.run(query, names=names, limit=limit)
        return [r["id"] for r in records if r.get("id")]


@mcp.tool(
    name="kg_answer",
    title="Answer From GraphRAG",
    description="Answer a question using hybrid retrieval over Qdrant vectors and Neo4j graph context.",
    tags={"knowledge-graph", "rag", "qa"},
)
def kg_answer(question: str) -> dict[str, Any]:
    """Return a grounded answer from the indexed knowledge graph."""
    try:
        answer = answer_question(question)
        return {
            "question": question,
            "answer": answer,
        }
    except Exception as exc:
        return {
            "question": question,
            "error": f"kg_answer failed: {exc}",
        }


@mcp.tool(
    name="kg_search_chunks",
    title="Semantic Chunk Search",
    description="Find top semantic text chunks from Qdrant with metadata payload.",
    tags={"knowledge-graph", "vector", "qdrant", "search"},
)
def kg_search_chunks(query: str, limit: int = 5) -> dict[str, Any]:
    """Search indexed text units semantically in Qdrant."""
    try:
        cfg = get_settings()
        embedder = E5Embedder()
        qdrant = QdrantStore()

        vec = embedder.embed_query(query)
        hits = qdrant.search(query_vector=vec, limit=max(1, min(limit, 20)))

        return {
            "query": query,
            "top_k": max(1, min(limit, 20)),
            "collection": cfg.qdrant_collection,
            "results": [_hit_to_dict(h) for h in hits],
        }
    except Exception as exc:
        return {
            "query": query,
            "error": f"kg_search_chunks failed: {exc}",
        }


@mcp.tool(
    name="kg_find_entities",
    title="Find Entities",
    description="Search entities by keyword in Neo4j (name/type/description).",
    tags={"knowledge-graph", "neo4j", "entity", "search"},
)
def kg_find_entities(keyword: str, limit: int = 10) -> dict[str, Any]:
    """Find matching entities in Neo4j by fuzzy keyword."""
    neo4j = Neo4jStore()
    try:
        query = """
        MATCH (e:Entity)
        WHERE toLower(e.name) CONTAINS toLower($keyword)
           OR toLower(coalesce(e.type, '')) CONTAINS toLower($keyword)
           OR toLower(coalesce(e.description, '')) CONTAINS toLower($keyword)
        RETURN e.id AS id, e.name AS name, e.type AS type, e.description AS description
        ORDER BY e.name
        LIMIT $limit
        """
        with neo4j.driver.session() as session:
            records = session.run(query, keyword=keyword, limit=max(1, min(limit, 50)))
            rows = [
                {
                    "id": r.get("id"),
                    "name": r.get("name"),
                    "type": r.get("type"),
                    "description": r.get("description"),
                }
                for r in records
            ]

        return {
            "keyword": keyword,
            "count": len(rows),
            "results": rows,
        }
    except Exception as exc:
        return {
            "keyword": keyword,
            "error": f"kg_find_entities failed: {exc}",
        }
    finally:
        neo4j.close()


@mcp.tool(
    name="kg_entity_context",
    title="Entity Neighborhood Context",
    description="Get graph relationships and community summaries around entities by IDs or names.",
    tags={"knowledge-graph", "neo4j", "context"},
)
def kg_entity_context(
    entity_ids: list[str] | None = None,
    entity_names: list[str] | None = None,
    max_hops: int = 2,
    limit: int = 50,
) -> dict[str, Any]:
    """Return relationship lines and community summaries for selected entities."""
    neo4j = Neo4jStore()
    try:
        resolved_ids: list[str] = []
        if entity_ids:
            resolved_ids.extend([x for x in entity_ids if x])
        if entity_names:
            by_names = _resolve_entity_ids_by_names(neo4j, [n for n in entity_names if n], limit=30)
            for item in by_names:
                if item not in resolved_ids:
                    resolved_ids.append(item)

        if not resolved_ids:
            return {
                "entity_ids": [],
                "graph_relations": [],
                "community_summaries": [],
                "message": "No entity IDs resolved. Provide entity_ids or entity_names.",
            }

        graph_rows = neo4j.neighborhood_context(
            entity_ids=resolved_ids,
            max_hops=max(1, min(max_hops, 3)),
            limit=max(1, min(limit, 200)),
        )
        summaries = neo4j.community_summaries(entity_ids=resolved_ids)

        return {
            "entity_ids": resolved_ids,
            "graph_relations": graph_rows,
            "community_summaries": summaries,
            "counts": {
                "relations": len(graph_rows),
                "summaries": len(summaries),
            },
        }
    except Exception as exc:
        return {
            "entity_ids": entity_ids or [],
            "entity_names": entity_names or [],
            "error": f"kg_entity_context failed: {exc}",
        }
    finally:
        neo4j.close()


@mcp.tool(
    name="kg_health",
    title="Knowledge Graph Health",
    description="Check quick connectivity and counts for Neo4j and Qdrant collections.",
    tags={"health", "neo4j", "qdrant", "knowledge-graph"},
)
def kg_health() -> dict[str, Any]:
    """Return health and size metadata of graph/vector stores."""
    cfg = get_settings()
    neo4j = Neo4jStore()
    try:
        with neo4j.driver.session() as session:
            entity_count = session.run("MATCH (e:Entity) RETURN count(e) AS c").single()["c"]
            text_unit_count = session.run("MATCH (t:TextUnit) RETURN count(t) AS c").single()["c"]
            relation_count = session.run("MATCH ()-[r:RELATES_TO]->() RETURN count(r) AS c").single()["c"]

        qdrant = QdrantStore()
        collection_info = qdrant.client.get_collection(qdrant.collection)

        return {
            "neo4j": {
                "uri": cfg.neo4j_uri,
                "entity_count": entity_count,
                "text_unit_count": text_unit_count,
                "relation_count": relation_count,
            },
            "qdrant": {
                "url": cfg.qdrant_url,
                "collection": qdrant.collection,
                "points_count": getattr(collection_info, "points_count", None),
            },
            "status": "ok",
        }
    except Exception as exc:
        return {
            "status": "error",
            "error": f"kg_health failed: {exc}",
        }
    finally:
        neo4j.close()


if __name__ == "__main__":
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
    show_banner = os.getenv("MCP_SHOW_BANNER", "0") in {"1", "true", "yes"}

    if transport in {"http", "sse", "streamable-http"}:
        host = os.getenv("MCP_HOST", "127.0.0.1")
        port = int(os.getenv("MCP_PORT", "8766"))
        mcp.run(
            transport=transport,
            host=host,
            port=port,
            show_banner=show_banner,
        )
    else:
        mcp.run(
            transport="stdio",
            show_banner=show_banner,
        )
