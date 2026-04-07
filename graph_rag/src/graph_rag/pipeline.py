import os
from pathlib import Path

from graph_rag.chunking import load_text, split_text
from graph_rag.embedding import E5Embedder
from graph_rag.extractor import parse_extraction
from graph_rag.llm import AzureLLM
from graph_rag.stores.neo4j_store import Neo4jStore
from graph_rag.stores.qdrant_store import QdrantStore



def index_documents(input_dir: str) -> None:
    llm = AzureLLM()
    embedder = E5Embedder()
    qdrant = QdrantStore()
    neo4j = Neo4jStore()

    neo4j.ensure_constraints()
    qdrant.ensure_collection(vector_size=1024)

    paths = sorted(Path(input_dir).glob("*.txt"))
    if not paths:
        print(f"No txt files found in {input_dir}")
        return

    for file_path in paths:
        doc_id = f"doc_{file_path.stem}"
        source = str(file_path)
        text = load_text(source)
        chunks = split_text(text)

        neo4j.upsert_document(doc_id=doc_id, source=source)
        vectors = embedder.embed_documents(chunks)

        points = []
        for idx, chunk in enumerate(chunks):
            text_unit_id = f"{doc_id}_tu_{idx:04d}"
            chunk_id = f"chunk_{idx:04d}"

            neo4j.upsert_text_unit(
                text_unit_id=text_unit_id,
                doc_id=doc_id,
                text=chunk,
                chunk_index=idx,
            )

            raw = llm.extract_graph(chunk_text=chunk, doc_id=doc_id, chunk_id=chunk_id)
            extracted = parse_extraction(raw)

            for entity in extracted.entities:
                neo4j.upsert_entity(
                    entity_id=entity.id,
                    name=entity.name,
                    entity_type=entity.type,
                    description=entity.description,
                    text_unit_id=text_unit_id,
                )

            for rel in extracted.relationships:
                neo4j.upsert_relationship(
                    source_entity_id=rel.source_entity_id,
                    target_entity_id=rel.target_entity_id,
                    relation=rel.relation,
                    weight=rel.weight,
                    evidence=rel.evidence,
                )

            for claim in extracted.claims:
                neo4j.upsert_claim(
                    claim_id=claim.id,
                    text=claim.text,
                    confidence=claim.confidence,
                    text_unit_id=text_unit_id,
                )

            if extracted.community is not None:
                neo4j.upsert_community(
                    community_id=extracted.community.id,
                    summary=extracted.community.summary,
                    entity_ids=extracted.community.entity_ids,
                    text_unit_id=text_unit_id,
                )

            payload = {
                "type": "text_unit",
                "doc_id": doc_id,
                "text_unit_id": text_unit_id,
                "chunk_index": idx,
                "source": source,
                "entity_ids": [e.id for e in extracted.entities],
                "community_id": extracted.community.id if extracted.community else None,
                "text": chunk,
            }
            points.append(qdrant.point(text_unit_id, vectors[idx], payload))

        qdrant.upsert_points(points)
        print(f"Indexed {file_path.name}: {len(chunks)} chunks")

    neo4j.close()


if __name__ == "__main__":
    index_documents(os.getenv("GRAPH_RAG_INPUT_DIR", "input"))
