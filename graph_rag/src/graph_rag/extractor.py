from graph_rag.models import Claim, Community, Entity, ExtractionResult, Relationship


def parse_extraction(raw: dict) -> ExtractionResult:
    entities = [
        Entity(
            id=item.get("id", ""),
            name=item.get("name", ""),
            type=item.get("type", "Concept"),
            description=item.get("description", ""),
        )
        for item in raw.get("entities", [])
        if item.get("id")
    ]

    relationships = [
        Relationship(
            source_entity_id=item.get("source_entity_id", ""),
            target_entity_id=item.get("target_entity_id", ""),
            relation=item.get("relation", "RELATED_TO"),
            weight=float(item.get("weight", 1.0)),
            evidence=item.get("evidence", ""),
        )
        for item in raw.get("relationships", [])
        if item.get("source_entity_id") and item.get("target_entity_id")
    ]

    claims = [
        Claim(
            id=item.get("id", ""),
            text=item.get("text", ""),
            confidence=float(item.get("confidence", 0.7)),
        )
        for item in raw.get("claims", [])
        if item.get("id") and item.get("text")
    ]

    community_obj = raw.get("community") or {}
    community = None
    if community_obj.get("id"):
        community = Community(
            id=community_obj.get("id", ""),
            summary=community_obj.get("summary", ""),
            entity_ids=community_obj.get("entity_ids", []) or [],
        )

    return ExtractionResult(
        entities=entities,
        relationships=relationships,
        claims=claims,
        community=community,
        raw=raw,
    )
