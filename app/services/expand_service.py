from typing import Optional
from app.db.neo4j import get_session


# -------------------------------------------------------
# CodeableConcept → Patients (N)
# -------------------------------------------------------
def build_patient_group_from_cc(cc_id: int):
    with get_session() as session:
        res = session.run(
            """
            MATCH (cc:CodeableConcept)
            WHERE id(cc) = $ccid
            MATCH (cc)-[:REFERENCES]->(c:Condition)
            MATCH (c)-[:REFERENCES]->(p:Patient)
            WITH DISTINCT p
            RETURN count(p) AS patientCount
            """,
            ccid=cc_id
        )

        row = res.single()
        if not row or row["patientCount"] == 0:
            return []

        return [{
            "data": {
                "id": f"ui:PatientGroup|{cc_id}",
                "type": "PatientGroup",
                "label": f"Patients ({row['patientCount']})",
                "expandable": True,
                "context": {
                    "ccId": cc_id
                }
            }
        }]


# -------------------------------------------------------
# Patients (N) → Gender
# -------------------------------------------------------
def build_gender_filters_from_cc(cc_id: int):
    with get_session() as session:
        res = session.run(
            """
            MATCH (cc:CodeableConcept)
            WHERE id(cc) = $ccid
            MATCH (cc)-[:REFERENCES]->(c:Condition)
            MATCH (c)-[:REFERENCES]->(p:Patient)
            WHERE p.gender IS NOT NULL
            WITH p.gender AS gender, count(DISTINCT p) AS cnt
            RETURN gender, cnt
            ORDER BY cnt DESC
            """,
            ccid=cc_id
        )

        return [{
            "data": {
                "id": f"ui:gender|{r['gender']}|{cc_id}",
                "type": "Gender",
                "label": f"{r['gender'].capitalize()} ({r['cnt']})",
                "expandable": True,
                "context": {
                    "ccId": cc_id,
                    "gender": r["gender"]
                }
            }
        } for r in res]


# -------------------------------------------------------
# Gender → Region
# -------------------------------------------------------
def build_region_filters_from_cc(cc_id: int, gender: Optional[str]):
    with get_session() as session:
        res = session.run(
            """
            MATCH (cc:CodeableConcept)
            WHERE id(cc) = $ccid
            MATCH (cc)-[:REFERENCES]->(c:Condition)
            MATCH (c)-[:REFERENCES]->(p:Patient)
            WHERE ($gender IS NULL OR p.gender = $gender)
              AND p.address IS NOT NULL
            WITH DISTINCT p
            WITH
              apoc.text.regexGroups(toString(p.address), "state='([^']+)'") AS rg,
              p
            WITH
              CASE WHEN size(rg) > 0 THEN rg[0][1] ELSE null END AS state,
              count(p) AS cnt
            WHERE state IS NOT NULL
            RETURN state, cnt
            ORDER BY cnt DESC
            """,
            ccid=cc_id,
            gender=gender
        )

        return [{
            "data": {
                "id": f"ui:region|{r['state']}|{cc_id}",
                "type": "Region",
                "label": f"{r['state']} ({r['cnt']})",
                "expandable": True,
                "context": {
                    "ccId": cc_id,
                    "gender": gender,
                    "state": r["state"]
                }
            }
        } for r in res]


# -------------------------------------------------------
# Region → Patient
# -------------------------------------------------------
def build_patients_from_cc(
    cc_id: int,
    gender: Optional[str],
    state: Optional[str]
):
    with get_session() as session:
        res = session.run(
            """
            MATCH (cc:CodeableConcept)
            WHERE id(cc) = $ccid
            MATCH (cc)-[:REFERENCES]->(c:Condition)
            MATCH (c)-[:REFERENCES]->(p:Patient)
            WHERE ($gender IS NULL OR p.gender = $gender)
              AND (
                $state IS NULL OR
                (p.address IS NOT NULL AND p.address CONTAINS "state='" + $state + "'")
              )
            RETURN DISTINCT id(p) AS pid
            LIMIT 50
            """,
            ccid=cc_id,
            gender=gender,
            state=state
        )

        return [{
            "data": {
                "id": f"ui:patient|{r['pid']}",
                "type": "Patient",
                "label": "Patient",
                "expandable": True,
                "context": {
                    "patientId": r["pid"]
                }
            }
        } for r in res]


# -------------------------------------------------------
# Patient → Conditions
# -------------------------------------------------------
def build_patient_conditions(patient_id: int):
    with get_session() as session:
        res = session.run(
            """
            MATCH (p:Patient)
            WHERE id(p) = $pid
            MATCH (c:Condition)-[:REFERENCES]->(p)
            MATCH (cc:CodeableConcept)-[:REFERENCES]->(c)
            WITH c, cc,
                 apoc.text.regexGroups(
                   toString(c.code),
                   "display='([^']+)'"
                 ) AS codeMatch
            RETURN
              id(c) AS cid,
              id(cc) AS ccId,
              coalesce(codeMatch[0][1], cc.text, 'Condition') AS label,
              apoc.text.clean(toString(c.clinicalStatus)) AS clinicalStatus,
              apoc.text.clean(toString(c.verificationStatus)) AS verificationStatus,
              c.onsetDateTime AS onset
            LIMIT 50
            """,
            pid=patient_id
        )

        return [{
            "data": {
                "id": f"ui:Condition|{r['cid']}",
                "type": "Condition",
                "label": r["label"],
                "expandable": True,
                "context": {
                    "ccId": r["ccId"]
                },
                "meta": {
                    "clinicalStatus": r["clinicalStatus"],
                    "verificationStatus": r["verificationStatus"],
                    "onset": r["onset"]
                }
            }
        } for r in res]


# -------------------------------------------------------
# Patient → Observations
# -------------------------------------------------------
def build_patient_observations(patient_id: int):
    with get_session() as session:
        res = session.run(
            """
            MATCH (p:Patient)
            WHERE id(p) = $pid
            MATCH (p)-[:REFERENCES]->(o:Observation)
            MATCH (o)-[:REFERENCES]->(cc:CodeableConcept)
            WITH o, cc,
                 apoc.text.regexGroups(
                   toString(o.code),
                   "display='([^']+)'"
                 ) AS codeMatch,
                 coalesce(
                   toString(o.value),
                   toString(o.valueQuantity),
                   toString(o.component),
                   ''
                 ) AS rawValue
            RETURN
              id(o) AS oid,
              id(cc) AS ccId,
              coalesce(codeMatch[0][1], cc.text, 'Observation') AS label,
              CASE
                WHEN size(rawValue) > 80 THEN substring(rawValue, 0, 80) + '…'
                ELSE rawValue
              END AS value,
              o.effectiveDateTime AS date
            LIMIT 1000
            """,
            pid=patient_id
        )

        return [{
            "data": {
                "id": f"ui:Observation|{r['oid']}",
                "type": "Observation",
                "label": f"{r['label']} : {r['value']}",
                "expandable": True,
                "context": {
                    "ccId": r["ccId"]
                },
                "meta": {
                    "date": r["date"]
                }
            }
        } for r in res]


# -------------------------------------------------------
# Patient → Allergies
# -------------------------------------------------------
def build_patient_allergies(patient_id: int):
    with get_session() as session:
        res = session.run(
            """
            MATCH (p:Patient)
            WHERE id(p) = $pid
            MATCH (p)-[:REFERENCES]->(a:AllergyIntolerance)
            MATCH (a)-[:REFERENCES]->(cc:CodeableConcept)
            WITH a, cc,
                 apoc.text.regexGroups(
                   toString(a.code),
                   "display='([^']+)'"
                 ) AS codeMatch
            RETURN
              id(a) AS aid,
              id(cc) AS ccId,
              coalesce(codeMatch[0][1], cc.text, 'Allergy') AS label,
              apoc.text.clean(toString(a.clinicalStatus)) AS status
            LIMIT 1000
            """,
            pid=patient_id
        )

        return [{
            "data": {
                "id": f"ui:Allergy|{r['aid']}",
                "type": "AllergyIntolerance",
                "label": r["label"],
                "expandable": True,
                "context": {
                    "ccId": r["ccId"]
                },
                "meta": {
                    "status": r["status"]
                }
            }
        } for r in res]


# -------------------------------------------------------
# Clinical resource → PatientGroup
# -------------------------------------------------------
def build_patient_group_from_resource(resource_type: str, resource_id: int):
    with get_session() as session:
        res = session.run(
            f"""
            MATCH (r:{resource_type})
            WHERE id(r) = $rid
            MATCH (r)-[:REFERENCES]->(p:Patient)
            RETURN count(DISTINCT p) AS patientCount
            """,
            rid=resource_id
        )

        row = res.single()
        if not row or row["patientCount"] == 0:
            return []

        return [{
            "data": {
                "id": f"ui:PatientGroup|{resource_type}|{resource_id}",
                "type": "PatientGroup",
                "label": f"Patients ({row['patientCount']})",
                "expandable": True,
                "context": {
                    "resourceType": resource_type,
                    "resourceId": resource_id
                }
            }
        }]
