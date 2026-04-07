import requests
from datetime import datetime
from email.utils import parsedate_to_datetime

from app.core.config import SEARXNG_BASE_URL


def _parse_datetime(value):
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

    # ISO-like formats
    iso_candidate = raw.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(iso_candidate)
    except Exception:
        pass

    # RFC-2822 formats
    try:
        return parsedate_to_datetime(raw)
    except Exception:
        return None


def search_tool(query: str):
    endpoint = f"{SEARXNG_BASE_URL.rstrip('/')}/search"
    headers = {
        "User-Agent": "Mozilla/5.0"
    }
    params = {
        "q": query,
        "format": "json",
    }

    try:
        response = requests.get(endpoint, params=params, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        return {
            "error": f"SearXNG request failed: {exc}",
            "query": query,
            "results": [],
        }

    results = []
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

    # Prefer latest article when datetime is available.
    dated = []
    undated = []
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
        "results": ordered[:5],
    }