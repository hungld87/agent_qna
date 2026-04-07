from datetime import datetime
from typing import Optional

from elasticsearch import Elasticsearch

from app.core.config import (
    ELASTICSEARCH_INDEX,
    ELASTICSEARCH_PASSWORD,
    ELASTICSEARCH_URL,
    ELASTICSEARCH_USERNAME,
)
from app.core.logger import get_logger


logger = get_logger("memory.ltm")


def _get_client():
    kwargs = {"hosts": [ELASTICSEARCH_URL]}
    if ELASTICSEARCH_USERNAME and ELASTICSEARCH_PASSWORD:
        kwargs["basic_auth"] = (ELASTICSEARCH_USERNAME, ELASTICSEARCH_PASSWORD)
    return Elasticsearch(**kwargs)


def _ensure_index(client: Elasticsearch):
    if client.indices.exists(index=ELASTICSEARCH_INDEX):
        return

    client.indices.create(
        index=ELASTICSEARCH_INDEX,
        mappings={
            "properties": {
                "timestamp": {"type": "date"},
                "user_id": {"type": "keyword"},
                "conversation_id": {"type": "keyword"},
                "question": {"type": "text"},
                "final_answer": {"type": "text"},
                "keywords": {"type": "keyword"},
                "source": {
                    "properties": {
                        "title": {"type": "text"},
                        "url": {"type": "keyword"},
                        "published_at": {"type": "keyword"},
                        "summary": {"type": "text"},
                    }
                },
            }
        },
    )
    logger.info("[LTM] Created Elasticsearch index: %s", ELASTICSEARCH_INDEX)


def _extract_observations(history):
    observations = []
    for item in history or []:
        if isinstance(item, dict) and item.get("type") == "observation":
            data = item.get("data")
            if isinstance(data, dict):
                observations.append(data)
    return observations


def _extract_sources(history):
    observations = _extract_observations(history)
    search_obs = None
    open_obs = None
    summarize_obs = None

    for obs in observations:
        obs_type = obs.get("type")
        if obs_type == "search":
            search_obs = obs
        elif obs_type == "open_url":
            open_obs = obs
        elif obs_type == "summarize":
            summarize_obs = obs

    source = {}
    if search_obs:
        data = search_obs.get("data", {})
        results = data.get("results", []) if isinstance(data, dict) else []
        selected = None
        opened_url = open_obs.get("url") if isinstance(open_obs, dict) else None
        if opened_url:
            for item in results:
                if isinstance(item, dict) and item.get("url") == opened_url:
                    selected = item
                    break
        if selected is None and results:
            selected = results[0] if isinstance(results[0], dict) else None

        if isinstance(selected, dict):
            source = {
                "title": selected.get("title"),
                "url": selected.get("url"),
                "published_at": selected.get("published_at"),
            }

    if summarize_obs and summarize_obs.get("summary"):
        source["summary"] = summarize_obs.get("summary")

    return source


def save_memory(question: str, final_answer: str, history=None, user_id: str = "default-user", conversation_id: str = "default-conversation"):
    client = _get_client()
    _ensure_index(client)
    source = _extract_sources(history)
    document = {
        "timestamp": datetime.utcnow().isoformat(),
        "user_id": user_id,
        "conversation_id": conversation_id,
        "question": question,
        "final_answer": final_answer,
        "source": source,
        "keywords": [
            item
            for item in {
                *(question or "").lower().split(),
                *(final_answer or "").lower().split(),
                *((source.get("title") or "").lower().split() if source else []),
            }
            if len(item) > 1
        ],
    }

    response = client.index(index=ELASTICSEARCH_INDEX, document=document, refresh=True)
    logger.info("[LTM] Saved memory document id=%s", response.get("_id"))
    return {"id": response.get("_id"), **document}


def load_memory(query: str, user_id: str = "default-user", conversation_id: str = "default-conversation", limit: int = 3):
    if not query.strip():
        return []

    client = _get_client()
    _ensure_index(client)

    search_body = {
        "size": limit,
        "query": {
            "bool": {
                "filter": [
                    {"term": {"user_id": user_id}},
                ],
                "should": [
                    {
                        "term": {
                            "conversation_id": {
                                "value": conversation_id,
                                "boost": 4,
                            }
                        }
                    },
                    {
                        "multi_match": {
                            "query": query,
                            "fields": [
                                "question^3",
                                "final_answer^2",
                                "source.title^2",
                                "source.summary^2",
                            ],
                            "type": "best_fields",
                            "fuzziness": "AUTO",
                        }
                    },
                    {
                        "more_like_this": {
                            "fields": ["question", "final_answer", "source.summary"],
                            "like": query,
                            "min_term_freq": 1,
                            "min_doc_freq": 1,
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        },
        "sort": [
            "_score",
            {"timestamp": {"order": "desc"}},
        ],
    }

    response = client.search(index=ELASTICSEARCH_INDEX, body=search_body)
    hits = response.get("hits", {}).get("hits", [])

    memories = []
    for hit in hits:
        source = hit.get("_source", {})
        source_meta = source.get("source") or {}
        memories.append(
            {
                "id": hit.get("_id"),
                "score": hit.get("_score"),
                "question": source.get("question"),
                "final_answer": source.get("final_answer"),
                "source_title": source_meta.get("title"),
                "source_url": source_meta.get("url"),
                "published_at": source_meta.get("published_at"),
                "summary": source_meta.get("summary"),
                "timestamp": source.get("timestamp"),
                "user_id": source.get("user_id"),
                "conversation_id": source.get("conversation_id"),
            }
        )

    return memories


def list_memories(user_id: str, conversation_id: Optional[str] = None, limit: int = 20):
    client = _get_client()
    _ensure_index(client)

    filters = [{"term": {"user_id": user_id}}]
    if conversation_id:
        filters.append({"term": {"conversation_id": conversation_id}})

    response = client.search(
        index=ELASTICSEARCH_INDEX,
        body={
            "size": limit,
            "query": {"bool": {"filter": filters}},
            "sort": [{"timestamp": {"order": "desc"}}],
        },
    )

    items = []
    for hit in response.get("hits", {}).get("hits", []):
        source = hit.get("_source", {})
        items.append({"id": hit.get("_id"), **source})

    return items