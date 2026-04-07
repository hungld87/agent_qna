import os
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv
from fastmcp import FastMCP

load_dotenv()

SEARXNG_BASE_URL = os.getenv("SEARXNG_BASE_URL", "http://localhost:8080")

mcp = FastMCP("agent-tools")


def _parse_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None

    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value)
        except Exception:
            return None

    if not isinstance(value, str):
        return None

    raw = value.strip()
    if not raw:
        return None

    iso_candidate = raw.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(iso_candidate)
    except Exception:
        pass

    try:
        return parsedate_to_datetime(raw)
    except Exception:
        return None


def _split_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    chunks: List[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        chunk = cleaned[start:end]
        if chunk.strip():
            chunks.append(chunk)
        if end == length:
            break
        start = max(0, end - overlap)

    return chunks


def _parse_file_content(file_path: str) -> str:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = path.suffix.lower()

    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="ignore")

    try:
        from markitdown import MarkItDown  # lazy import
    except Exception as exc:
        raise RuntimeError("markitdown is required to parse this file type") from exc

    md = MarkItDown()
    result = md.convert(str(path))
    text_content = getattr(result, "text_content", None)
    if text_content and isinstance(text_content, str):
        return text_content

    return str(result)


@mcp.tool(
    name="search",
    title="Web Search",
    description="Search the web via SearXNG and return ranked results with title, url, snippet, and published_at.",
    tags={"search", "web", "searxng"},
)
def search(query: str, limit: int = 5) -> Dict[str, Any]:
    """Search the web via SearXNG and return top results sorted by recency when available."""
    endpoint = f"{SEARXNG_BASE_URL.rstrip('/')}/search"
    params = {
        "q": query,
        "format": "json",
    }
    headers = {
        "User-Agent": "Mozilla/5.0",
    }

    try:
        response = requests.get(endpoint, params=params, headers=headers, timeout=20)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        return {
            "query": query,
            "results": [],
            "error": f"SearXNG request failed: {exc}",
        }

    results: List[Dict[str, Any]] = []
    for item in data.get("results", []):
        published_raw = (
            item.get("publishedDate")
            or item.get("published_date")
            or item.get("pubdate")
            or item.get("date")
            or item.get("published")
        )
        results.append(
            {
                "title": item.get("title"),
                "url": item.get("url"),
                "content": item.get("content"),
                "published_at": str(published_raw) if published_raw is not None else None,
            }
        )

    dated: List[Any] = []
    undated: List[Dict[str, Any]] = []
    for result in results:
        dt = _parse_datetime(result.get("published_at"))
        if dt is None:
            undated.append(result)
        else:
            dated.append((dt, result))

    dated.sort(key=lambda x: x[0], reverse=True)
    ordered = [r for _, r in dated] + undated

    return {
        "query": query,
        "count": min(limit, len(ordered)),
        "results": ordered[: max(1, limit)],
    }


@mcp.tool(
    name="parser",
    title="Document Parser",
    description="Parse a local document (.docx, .pptx, .txt, .md) into normalized text chunks.",
    tags={"parser", "document", "file"},
)
def parser(file_path: str, max_chars: int = 12000, chunk_size: int = 3000, overlap: int = 300) -> Dict[str, Any]:
    """Parse a local file into text and chunks (.pdf, .docx, .pptx, .txt, .md)."""
    path = Path(file_path)
    extension = path.suffix.lower()
    allowed = {".pdf", ".docx", ".pptx", ".txt", ".md"}
    if extension not in allowed:
        return {
            "file_path": file_path,
            "error": "Unsupported file type. Allowed: pdf, docx, pptx, txt, md",
        }

    try:
        text = _parse_file_content(file_path)
    except Exception as exc:
        return {
            "file_path": file_path,
            "error": f"Parse failed: {exc}",
        }

    if not text or not text.strip():
        return {
            "file_path": file_path,
            "error": "Parsed text is empty",
        }

    clipped_text = text[: max_chars] if max_chars > 0 else text
    chunks = _split_text(clipped_text, chunk_size=max(200, chunk_size), overlap=max(0, overlap))

    return {
        "file_path": file_path,
        "filename": path.name,
        "extension": extension,
        "total_chars": len(text),
        "returned_chars": len(clipped_text),
        "chunk_count": len(chunks),
        "chunks": chunks,
    }


if __name__ == "__main__":
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
    show_banner = os.getenv("MCP_SHOW_BANNER", "0") in {"1", "true", "yes"}

    if transport in {"http", "sse", "streamable-http"}:
        host = os.getenv("MCP_HOST", "127.0.0.1")
        port = int(os.getenv("MCP_PORT", "8765"))
        mcp.run(
            transport=transport,
            host=host,
            port=port,
            show_banner=show_banner,
        )
    else:
        # stdio is for machine-to-machine communication; avoid writing extras on stdout.
        mcp.run(
            transport="stdio",
            show_banner=show_banner,
        )
