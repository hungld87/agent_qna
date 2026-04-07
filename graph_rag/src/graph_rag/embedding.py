from sentence_transformers import SentenceTransformer

from graph_rag.config import get_settings


class E5Embedder:
    def __init__(self) -> None:
        cfg = get_settings()
        self._model_name = cfg.embedding_model_name
        self._model = SentenceTransformer(self._model_name)

    @staticmethod
    def _to_query(text: str, task: str = "Given a question, retrieve relevant passages") -> str:
        return f"Instruct: {task}\\nQuery: {text}"

    def embed_query(self, query: str) -> list[float]:
        q = self._to_query(query)
        vector = self._model.encode([q], normalize_embeddings=True)[0]
        return vector.tolist()

    def embed_documents(self, docs: list[str]) -> list[list[float]]:
        vectors = self._model.encode(docs, normalize_embeddings=True)
        return [v.tolist() for v in vectors]
