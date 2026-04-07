from pathlib import Path


def load_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8", errors="ignore")


def split_text(text: str, chunk_size: int = 2400, overlap: int = 300) -> list[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    chunks = []
    start = 0
    total = len(cleaned)

    while start < total:
        end = min(start + chunk_size, total)
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end == total:
            break
            start = max(0, end - overlap)

    return chunks
