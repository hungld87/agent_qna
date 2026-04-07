from dataclasses import dataclass, field
from typing import Any


@dataclass
class Entity:
    id: str
    name: str
    type: str
    description: str = ""


@dataclass
class Relationship:
    source_entity_id: str
    target_entity_id: str
    relation: str
    weight: float = 1.0
    evidence: str = ""


@dataclass
class Claim:
    id: str
    text: str
    confidence: float = 0.7


@dataclass
class TextUnit:
    id: str
    doc_id: str
    text: str
    chunk_index: int


@dataclass
class Community:
    id: str
    summary: str
    entity_ids: list[str] = field(default_factory=list)


@dataclass
class ExtractionResult:
    entities: list[Entity] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
    community: Community | None = None
    raw: dict[str, Any] = field(default_factory=dict)
