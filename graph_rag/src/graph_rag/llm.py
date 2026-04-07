import json
import re
from openai import AzureOpenAI

from graph_rag.config import get_settings


class AzureLLM:
    def __init__(self) -> None:
        cfg = get_settings()
        self._client = AzureOpenAI(
            api_key=cfg.azure_api_key,
            api_version=cfg.azure_api_version,
            azure_endpoint=cfg.azure_endpoint,
        )
        self._deployment = cfg.azure_deployment

    def _empty_graph(self, chunk_id: str) -> dict:
        return {
            "entities": [],
            "relationships": [],
            "claims": [],
            "community": {"id": f"com_{chunk_id}", "summary": "", "entity_ids": []},
        }

    def _extract_json(self, text: str) -> dict:
        cleaned = (text or "").strip()
        if not cleaned:
            raise ValueError("Empty LLM response")

        # Remove optional markdown code fences.
        cleaned = re.sub(r"^```(?:json)?\\s*", "", cleaned)
        cleaned = re.sub(r"\\s*```$", "", cleaned)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Fall back to the first JSON object found in free-form text.
            match = re.search(r"\{[\s\S]*\}", cleaned)
            if not match:
                raise
            return json.loads(match.group(0))

    def extract_graph(self, chunk_text: str, doc_id: str, chunk_id: str) -> dict:
        prompt = f"""
You are an information extraction engine.
Extract entities, relationships, claims and one community summary from the text.
Return strict JSON only with this schema:
{{
    "entities": [{{"id": "ent_x", "name": "...", "type": "Organization|Person|Location|Concept|Time|Requirement|Constraint|Test|System|Process", "description": "..."}}],
  "relationships": [{{"source_entity_id": "ent_x", "target_entity_id": "ent_y", "relation": "RELATION_NAME", "weight": 1.0, "evidence": "..."}}],
  "claims": [{{"id": "claim_x", "text": "...", "confidence": 0.0}}],
  "community": {{"id": "com_{chunk_id}", "summary": "...", "entity_ids": ["ent_x"]}}
}}

Rules:
- Keep IDs stable and simple snake-case.
- Use only entities that appear in text.
- Write relation in uppercase snake case.
- Keep claim confidence between 0 and 1.
- For requirements/constraints, capture the exact value or threshold stated (e.g., "<=8 seconds").
- For relationships, prefer specific relation types: REQUIRES, DEPENDS_ON, VALIDATES, VIOLATES, MEASURED_BY, TRIGGERS, TESTED_BY.

Document ID: {doc_id}
Chunk ID: {chunk_id}
Text:
{chunk_text}
"""
        try:
            resp = self._client.chat.completions.create(
                model=self._deployment,
                messages=[
                    {"role": "system", "content": "Return strict JSON only."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
            )
            # openai 2.x may return a raw string on content-filter / error paths
            if isinstance(resp, str):
                return self._extract_json(resp) if resp.strip().startswith("{") else self._empty_graph(chunk_id)
            content = resp.choices[0].message.content or ""
            return self._extract_json(content)
        except Exception:
            return self._empty_graph(chunk_id)

    def answer(self, question: str, context: str) -> str:
        prompt = f"""
You are a GraphRAG analytical assistant. Answer the question using ONLY the context below.

STRICT RULES:
1. Every claim MUST be backed by a direct quote or reference from the context.
   - Cite as [Snippet N] for text passages, [Graph: X --[REL]--> Y] for graph relations, [Community: ...] for summaries.
2. If a numeric threshold or SLA value appears in context, you MUST include it verbatim (e.g., "<= 8 seconds", "99.5%/month").
3. For causal questions, explicitly trace the chain: A -> causes -> B -> leads to -> C.
4. If the context does NOT contain sufficient evidence for a claim, write: "Not found in context."
   Do NOT infer, assume, or use knowledge outside the context.
5. Format each answer point as:
   **[Point N]** <claim>
   Evidence: <direct quote or reference>
   Confidence: High / Medium / Low (based on how directly the context supports the claim)

Question: {question}

Context:
{context}
"""
        resp = self._client.chat.completions.create(
            model=self._deployment,
            messages=[
                {"role": "system", "content": (
                    "You are a strict evidence-based analyst. "
                    "Never make claims without citing the exact source from the provided context. "
                    "Never use outside knowledge. "
                    "If context is insufficient, say so explicitly."
                )},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )
        return (resp.choices[0].message.content or "").strip()
