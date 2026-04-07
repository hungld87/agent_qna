from graph_rag.config import get_settings
from graph_rag.embedding import E5Embedder
from graph_rag.llm import AzureLLM
from graph_rag.stores.neo4j_store import Neo4jStore
from graph_rag.stores.qdrant_store import QdrantStore



def _build_context(qdrant_hits, graph_rows: list[str], community_summaries: list[str] = []) -> str:
    snippet_lines = []
    for i, hit in enumerate(qdrant_hits, start=1):
        payload = hit.payload or {}
        snippet = payload.get("text", "")
        snippet_lines.append(
            f"[Snippet {i}] text_unit_id={payload.get('text_unit_id')} score={getattr(hit, 'score', None)}\\n{snippet}"
        )

    graph_lines = [f"[Graph relation] {row}" for row in graph_rows] if graph_rows else []
    community_lines = [f"[Community summary] {s}" for s in community_summaries if s] if community_summaries else []
    parts = snippet_lines + community_lines + graph_lines
    return "\\n\\n".join(parts)



def answer_question(question: str) -> str:
    cfg = get_settings()
    embedder = E5Embedder()
    qdrant = QdrantStore()
    neo4j = Neo4jStore()
    llm = AzureLLM()

    query_vec = embedder.embed_query(question)
    hits = qdrant.search(query_vector=query_vec, limit=cfg.top_k)

    entity_ids = []
    for hit in hits:
        payload = hit.payload or {}
        for item in payload.get("entity_ids", []):
            if item not in entity_ids:
                entity_ids.append(item)

    graph_rows = neo4j.neighborhood_context(entity_ids=entity_ids, max_hops=2, limit=50)
    summaries = neo4j.community_summaries(entity_ids=entity_ids)
    context = _build_context(hits, graph_rows, summaries)
    answer = llm.answer(question=question, context=context)
    neo4j.close()
    return answer
