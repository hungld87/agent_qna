import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    azure_api_key: str
    azure_endpoint: str
    azure_api_version: str
    azure_deployment: str

    qdrant_url: str
    qdrant_api_key: str | None
    qdrant_collection: str

    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str

    embedding_model_name: str
    top_k: int



def get_settings() -> Settings:
    return Settings(
        azure_api_key=os.getenv("AZURE_OPENAI_API_KEY", ""),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", ""),
        azure_api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
        azure_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", ""),
        qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333"),
        qdrant_api_key=os.getenv("QDRANT_API_KEY") or None,
        qdrant_collection=os.getenv("QDRANT_COLLECTION", "graph_rag_chunks"),
        neo4j_uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        neo4j_user=os.getenv("NEO4J_USER", "neo4j"),
        neo4j_password=os.getenv("NEO4J_PASSWORD", "neo4j_password"),
        embedding_model_name=os.getenv(
            "EMBEDDING_MODEL_NAME",
            "intfloat/multilingual-e5-large-instruct",
        ),
            top_k=int(os.getenv("TOP_K", "8")),
    )
