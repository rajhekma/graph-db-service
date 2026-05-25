from app.db.neo4j import get_session


def search_codeable_concepts(search_text: str):
    if not search_text or not search_text.strip():
        return []

    with get_session() as session:
        res = session.run(
            """
            MATCH (cc:CodeableConcept)
            WHERE apoc.text.clean(cc.text) CONTAINS apoc.text.clean($q)
            RETURN id(cc) AS ccNodeId, cc.text AS label
            """,
            q=search_text
        )

        return [r.data() for r in res]
