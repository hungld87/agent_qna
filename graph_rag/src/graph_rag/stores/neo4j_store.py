from neo4j import GraphDatabase

from graph_rag.config import get_settings


class Neo4jStore:
    def __init__(self) -> None:
        cfg = get_settings()
        self.driver = GraphDatabase.driver(cfg.neo4j_uri, auth=(cfg.neo4j_user, cfg.neo4j_password))

    def close(self) -> None:
        self.driver.close()

    def ensure_constraints(self) -> None:
        stmts = [
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT textunit_id IF NOT EXISTS FOR (n:TextUnit) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT community_id IF NOT EXISTS FOR (n:Community) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT document_id IF NOT EXISTS FOR (n:Document) REQUIRE n.id IS UNIQUE",
            "CREATE CONSTRAINT claim_id IF NOT EXISTS FOR (n:Claim) REQUIRE n.id IS UNIQUE",
        ]
        with self.driver.session() as session:
            for stmt in stmts:
                session.run(stmt)

    def upsert_document(self, doc_id: str, source: str) -> None:
        with self.driver.session() as session:
            session.run(
                "MERGE (d:Document {id: $doc_id}) SET d.source = $source",
                doc_id=doc_id,
                source=source,
            )

    def upsert_text_unit(self, text_unit_id: str, doc_id: str, text: str, chunk_index: int) -> None:
        with self.driver.session() as session:
            session.run(
                """
                MERGE (t:TextUnit {id: $text_unit_id})
                SET t.text = $text, t.chunk_index = $chunk_index
                WITH t
                MATCH (d:Document {id: $doc_id})
                MERGE (d)-[:HAS_TEXT_UNIT]->(t)
                """,
                text_unit_id=text_unit_id,
                doc_id=doc_id,
                text=text,
                chunk_index=chunk_index,
            )

    def upsert_entity(self, entity_id: str, name: str, entity_type: str, description: str, text_unit_id: str) -> None:
        with self.driver.session() as session:
            session.run(
                """
                MERGE (e:Entity {id: $entity_id})
                SET e.name = $name, e.type = $entity_type, e.description = $description
                WITH e
                MATCH (t:TextUnit {id: $text_unit_id})
                MERGE (e)-[:MENTIONED_IN]->(t)
                """,
                entity_id=entity_id,
                name=name,
                entity_type=entity_type,
                description=description,
                text_unit_id=text_unit_id,
            )

    def upsert_relationship(self, source_entity_id: str, target_entity_id: str, relation: str, weight: float, evidence: str) -> None:
        with self.driver.session() as session:
            session.run(
                """
                MATCH (s:Entity {id: $source_entity_id})
                MATCH (t:Entity {id: $target_entity_id})
                MERGE (s)-[r:RELATES_TO {relation: $relation}]->(t)
                SET r.weight = $weight, r.evidence = $evidence
                """,
                source_entity_id=source_entity_id,
                target_entity_id=target_entity_id,
                relation=relation,
                weight=weight,
                evidence=evidence,
            )

    def upsert_claim(self, claim_id: str, text: str, confidence: float, text_unit_id: str) -> None:
        with self.driver.session() as session:
            session.run(
                """
                MERGE (c:Claim {id: $claim_id})
                SET c.text = $text, c.confidence = $confidence
                WITH c
                MATCH (t:TextUnit {id: $text_unit_id})
                MERGE (c)-[:EXTRACTED_FROM]->(t)
                """,
                claim_id=claim_id,
                text=text,
                confidence=confidence,
                text_unit_id=text_unit_id,
            )

    def upsert_community(self, community_id: str, summary: str, entity_ids: list[str], text_unit_id: str) -> None:
        with self.driver.session() as session:
            session.run(
                "MERGE (c:Community {id: $community_id}) SET c.summary = $summary",
                community_id=community_id,
                summary=summary,
            )
            session.run(
                """
                MATCH (t:TextUnit {id: $text_unit_id})
                MATCH (c:Community {id: $community_id})
                MERGE (t)-[:IN_COMMUNITY]->(c)
                """,
                text_unit_id=text_unit_id,
                community_id=community_id,
            )
            for entity_id in entity_ids:
                session.run(
                    """
                    MATCH (e:Entity {id: $entity_id})
                    MATCH (c:Community {id: $community_id})
                    MERGE (e)-[:BELONGS_TO]->(c)
                    """,
                    entity_id=entity_id,
                    community_id=community_id,
                )

    def neighborhood_context(self, entity_ids: list[str], max_hops: int = 2, limit: int = 60) -> list[str]:
        if not entity_ids:
            return []
        query = """
        MATCH (e:Entity)
        WHERE e.id IN $entity_ids
        OPTIONAL MATCH (e)-[r1:RELATES_TO]-(n1:Entity)
        OPTIONAL MATCH (n1)-[r2:RELATES_TO]-(n2:Entity)
        RETURN
            e.name AS src,
            r1.relation AS rel1,
            n1.name AS mid,
            r2.relation AS rel2,
            n2.name AS dst,
            r1.evidence AS evidence
        LIMIT $limit
        """
        with self.driver.session() as session:
            records = session.run(query, entity_ids=entity_ids, limit=limit)
            lines = []
            seen: set[str] = set()
            for r in records:
                if r["src"] and r["rel1"] and r["mid"]:
                    triple = f"{r['src']} --[{r['rel1']}]--> {r['mid']}"
                    if r["evidence"]:
                        triple += f" (evidence: {r['evidence']})"
                    if triple not in seen:
                        seen.add(triple)
                        lines.append(triple)
                if r["mid"] and r["rel2"] and r["dst"]:
                    triple2 = f"{r['mid']} --[{r['rel2']}]--> {r['dst']}"
                    if triple2 not in seen:
                        seen.add(triple2)
                        lines.append(triple2)
            return lines

    def community_summaries(self, entity_ids: list[str]) -> list[str]:
        if not entity_ids:
            return []
        query = """
        MATCH (e:Entity)-[:BELONGS_TO]->(c:Community)
        WHERE e.id IN $entity_ids
        RETURN DISTINCT c.summary AS summary
        """
        with self.driver.session() as session:
            records = session.run(query, entity_ids=entity_ids)
            return [r["summary"] for r in records if r["summary"]]
