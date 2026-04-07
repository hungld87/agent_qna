import asyncio
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from graph_rag.config import get_settings
from graph_rag.pipeline import index_documents
from graph_rag.query import answer_question
from graph_rag.stores.neo4j_store import Neo4jStore
from graph_rag.stores.qdrant_store import QdrantStore

app = FastAPI(title="GraphRAG API", version="1.0.0")


class IndexRequest(BaseModel):
    input_dir: str


class QueryRequest(BaseModel):
    question: str


def _validate_input_dir(path: str) -> Path:
    input_path = Path(path).resolve()
    if not input_path.exists() or not input_path.is_dir():
        raise HTTPException(status_code=400, detail=f"Input directory does not exist: {path}")
    return input_path


@app.get("/health")
def health() -> dict[str, Any]:
    cfg = get_settings()
    neo4j = Neo4jStore()
    try:
        with neo4j.driver.session() as session:
            session.run("RETURN 1 AS ok").single()

        qdrant = QdrantStore()
        collection_exists = qdrant.client.collection_exists(collection_name=qdrant.collection)

        return {
            "status": "ok",
            "neo4j_uri": cfg.neo4j_uri,
            "qdrant_url": cfg.qdrant_url,
            "qdrant_collection": cfg.qdrant_collection,
            "qdrant_collection_exists": bool(collection_exists),
        }
    except Exception as exc:
        return {
            "status": "error",
            "error": str(exc),
        }
    finally:
        neo4j.close()


@app.post("/index")
async def index(req: IndexRequest) -> dict[str, Any]:
    input_path = _validate_input_dir(req.input_dir)

    txt_files = sorted(input_path.glob("*.txt"))
    if not txt_files:
        raise HTTPException(status_code=400, detail=f"No .txt files found in {input_path}")

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, index_documents, str(input_path))

    return {
        "status": "ok",
        "indexed_files": len(txt_files),
        "input_dir": str(input_path),
    }


@app.post("/query")
async def query(req: QueryRequest) -> dict[str, Any]:
    question = (req.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")

    loop = asyncio.get_event_loop()
    answer = await loop.run_in_executor(None, answer_question, question)
    return {
        "question": question,
        "answer": answer,
    }


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("GRAPH_RAG_API_HOST", "0.0.0.0")
    port = int(os.getenv("GRAPH_RAG_API_PORT", "8001"))
    uvicorn.run("graph_rag.api_main:app", host=host, port=port, reload=False)
