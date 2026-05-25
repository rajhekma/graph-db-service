# Disease Analysis — Run Guide & Technical Reference

`disease_analysis` is a **FHIR graph explorer** inside `hekma_data_pipleline`. It lets you search medical concepts in Neo4j and drill down interactively to patients, conditions, observations, and allergies.

It is **not tied to a clinical trial** — unlike `CLINICALKG`, which visualizes trial matching results from MySQL.

---

## How to Run

This repo is the **standalone** graph-db-service extracted from the `disease_analysis` module in `hekma_data_pipleline`.

### Step 1 — Start the backend

```powershell
cd C:\Users\ADMIN\Documents\graph-db-service
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If the venv does not exist yet:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

**Required in `.env` (Neo4j only for this tool):**

```
NEO4J_URI=bolt://217.154.156.3:7687
NEO4J_USER=neo4j
NEO4J_PASS=test1234
```

No MySQL or OpenAI key is needed for `disease_analysis` alone.

### Step 2 — Optional UI (graphviz frontend)

```powershell
cd C:\Users\ADMIN\Documents\Hekma_gpt\graphviz\hekma_data_pipleline
npm install
npm run dev
```

Open: [http://localhost:5173](http://localhost:5173)

The graphviz frontend calls the backend at `http://127.0.0.1:8000`.

### Step 3 — Or test via Swagger / curl

- **Swagger docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Look for **SEARCH** and **GRAPH** tags

Routes are registered twice in `app.py`:


| Path                 | Same as                  |
| -------------------- | ------------------------ |
| `POST /search`       | `POST /api/search`       |
| `POST /graph/expand` | `POST /api/graph/expand` |


---

## Which Database? Where Are Patients?


| Question              | Answer                                           |
| --------------------- | ------------------------------------------------ |
| **Database**          | **Neo4j only** (graph DB)                        |
| **MySQL tables?**     | **None** — `disease_analysis` does not use MySQL |
| **Where is Patient?** | Neo4j node with label `:Patient`                 |
| **Patient ID**        | Neo4j internal node id (`id(p)`)                 |


There are no SQL tables like `patients`. Data lives as **nodes and relationships** in Neo4j.

### Graph Model (FHIR-style)

```
CodeableConcept  -[:REFERENCES]->  Condition  -[:REFERENCES]->  Patient
CodeableConcept  -[:REFERENCES]->  Observation  <-[:REFERENCES]-  Patient
CodeableConcept  <-[:REFERENCES]-  AllergyIntolerance  <-[:REFERENCES]-  Patient
```

### Node Labels Used


| Label                | Example properties                        |
| -------------------- | ----------------------------------------- |
| `CodeableConcept`    | `text` (e.g. "Diabetes")                  |
| `Condition`          | `code`, `clinicalStatus`, `onsetDateTime` |
| `Patient`            | `gender`, `address`, `id`                 |
| `Observation`        | `code`, `value`, `effectiveDateTime`      |
| `AllergyIntolerance` | `code`, `clinicalStatus`                  |


**Patients appear** when you expand:

```
CodeableConcept → PatientGroup → Gender → Region → Patient
```

---

## Module Structure

```
graph-db-service/
├── app/
│   ├── main.py               # FastAPI entry point
│   ├── config.py             # Environment config
│   ├── db/
│   │   └── neo4j.py          # Neo4j driver (reads .env)
│   ├── routers/
│   │   ├── search.py         # POST /search
│   │   └── graph.py          # POST /graph/expand
│   ├── schemas/
│   │   ├── search.py         # SearchRequest { query: str }
│   │   └── graph.py          # ExpandRequest { nodeType, context }
│   └── services/
│       ├── search_service.py # CodeableConcept text search
│       └── expand_service.py # Progressive graph expansion
```

**Connection config** (`app/db/neo4j.py`):

- `NEO4J_URI`
- `NEO4J_USER`
- `NEO4J_PASS`

---

## End-to-End Flow

```mermaid
flowchart TD
    A["POST /search { query: diabetes }"] --> B[Find CodeableConcept nodes]
    B --> C["User picks one → ccNodeId"]
    C --> D["POST /graph/expand nodeType=CodeableConcept"]
    D --> E[PatientGroup - count patients]
    E --> F["expand PatientGroup → Gender nodes"]
    F --> G["expand Gender → Region nodes"]
    G --> H["expand Region → Patient nodes"]
    H --> I["expand Patient → Conditions + Observations + Allergies"]
```



---

## Step-by-Step API Reference

### Step 1 — Search (`POST /search`)

**Request:**

```json
{ "query": "diabetes" }
```

**Cypher query:**

```cypher
MATCH (cc:CodeableConcept)
WHERE apoc.text.clean(cc.text) CONTAINS apoc.text.clean($q)
RETURN id(cc) AS ccNodeId, cc.text AS label
```

**What it does:** Finds medical concept nodes whose `text` contains your search term (case-insensitive via APOC).

**Response example:**

```json
[
  { "ccNodeId": 12345, "label": "Diabetes" },
  { "ccNodeId": 12346, "label": "Prediabetes" }
]
```

**Source:** `disease_analysis/services/search_service.py`

---

### Step 2 — Expand Concept → Patient Count (`POST /graph/expand`)

**Request:**

```json
{
  "nodeType": "CodeableConcept",
  "context": { "ccNodeId": 12345 }
}
```

**Cypher query:**

```cypher
MATCH (cc:CodeableConcept)
WHERE id(cc) = $ccid
MATCH (cc)-[:REFERENCES]->(c:Condition)
MATCH (c)-[:REFERENCES]->(p:Patient)
WITH DISTINCT p
RETURN count(p) AS patientCount
```

**What it does:** From the selected concept, follows `REFERENCES` to `Condition`, then to `Patient`, and counts distinct patients.

**Response:** One `PatientGroup` node, e.g. `"Patients (42)"`.

**Source:** `build_patient_group_from_cc()` in `expand_service.py`

---

### Step 3 — Expand PatientGroup → Gender

**Request:**

```json
{
  "nodeType": "PatientGroup",
  "context": { "ccId": 12345 }
}
```

**Cypher query:**

```cypher
MATCH (cc:CodeableConcept) WHERE id(cc) = $ccid
MATCH (cc)-[:REFERENCES]->(c:Condition)
MATCH (c)-[:REFERENCES]->(p:Patient)
WHERE p.gender IS NOT NULL
WITH p.gender AS gender, count(DISTINCT p) AS cnt
RETURN gender, cnt ORDER BY cnt DESC
```

**What it does:** Groups those patients by `p.gender` (male/female/etc.).

**Source:** `build_gender_filters_from_cc()` in `expand_service.py`

---

### Step 4 — Expand Gender → Region (State)

**Request:**

```json
{
  "nodeType": "Gender",
  "context": { "ccId": 12345, "gender": "female" }
}
```

**Cypher query:**

```cypher
MATCH (cc:CodeableConcept) WHERE id(cc) = $ccid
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
RETURN state, cnt ORDER BY cnt DESC
```

**What it does:** Filters patients by gender, parses `p.address` for `state='...'` using regex, and returns region counts.

**Source:** `build_region_filters_from_cc()` in `expand_service.py`

---

### Step 5 — Expand Region → Actual Patient Nodes

**Request:**

```json
{
  "nodeType": "Region",
  "context": { "ccId": 12345, "gender": "female", "state": "Massachusetts" }
}
```

**Cypher query:**

```cypher
MATCH (cc:CodeableConcept) WHERE id(cc) = $ccid
MATCH (cc)-[:REFERENCES]->(c:Condition)
MATCH (c)-[:REFERENCES]->(p:Patient)
WHERE ($gender IS NULL OR p.gender = $gender)
  AND (
    $state IS NULL OR
    (p.address IS NOT NULL AND p.address CONTAINS "state='" + $state + "'")
  )
RETURN DISTINCT id(p) AS pid
LIMIT 50
```

**What it does:** Returns up to **50 patient node IDs** — this is where individual **patients** appear in the explorer.

**Source:** `build_patients_from_cc()` in `expand_service.py`

---

### Step 6 — Expand Patient → Clinical Data

**Request:**

```json
{
  "nodeType": "Patient",
  "context": { "patientId": 98765 }
}
```

Runs **3 queries** and merges results:

#### A. Conditions

```cypher
MATCH (p:Patient) WHERE id(p) = $pid
MATCH (c:Condition)-[:REFERENCES]->(p)
MATCH (cc:CodeableConcept)-[:REFERENCES]->(c)
WITH c, cc,
     apoc.text.regexGroups(toString(c.code), "display='([^']+)'") AS codeMatch
RETURN
  id(c) AS cid,
  id(cc) AS ccId,
  coalesce(codeMatch[0][1], cc.text, 'Condition') AS label,
  apoc.text.clean(toString(c.clinicalStatus)) AS clinicalStatus,
  apoc.text.clean(toString(c.verificationStatus)) AS verificationStatus,
  c.onsetDateTime AS onset
LIMIT 50
```

**Source:** `build_patient_conditions()` in `expand_service.py`

#### B. Observations (labs, vitals)

```cypher
MATCH (p:Patient) WHERE id(p) = $pid
MATCH (p)-[:REFERENCES]->(o:Observation)
MATCH (o)-[:REFERENCES]->(cc:CodeableConcept)
WITH o, cc,
     apoc.text.regexGroups(toString(o.code), "display='([^']+)'") AS codeMatch,
     coalesce(toString(o.value), toString(o.valueQuantity), toString(o.component), '') AS rawValue
RETURN
  id(o) AS oid,
  id(cc) AS ccId,
  coalesce(codeMatch[0][1], cc.text, 'Observation') AS label,
  CASE WHEN size(rawValue) > 80 THEN substring(rawValue, 0, 80) + '…' ELSE rawValue END AS value,
  o.effectiveDateTime AS date
LIMIT 1000
```

**Source:** `build_patient_observations()` in `expand_service.py`

#### C. Allergies

```cypher
MATCH (p:Patient) WHERE id(p) = $pid
MATCH (p)-[:REFERENCES]->(a:AllergyIntolerance)
MATCH (a)-[:REFERENCES]->(cc:CodeableConcept)
WITH a, cc,
     apoc.text.regexGroups(toString(a.code), "display='([^']+)'") AS codeMatch
RETURN
  id(a) AS aid,
  id(cc) AS ccId,
  coalesce(codeMatch[0][1], cc.text, 'Allergy') AS label,
  apoc.text.clean(toString(a.clinicalStatus)) AS status
LIMIT 1000
```

**Source:** `build_patient_allergies()` in `expand_service.py`

---

### Step 7 — Expand Condition / Observation / Allergy → Back to PatientGroup

**Request:**

```json
{
  "nodeType": "Condition",
  "context": { "ccId": 12345 }
}
```

Re-runs the patient count query from the linked `CodeableConcept` to show how many patients share that concept.

**Source:** `build_patient_group_from_cc()` via `graph.py` router

---

## Quick Test Commands

```powershell
# 1. Search
curl -X POST http://127.0.0.1:8000/search `
  -H "Content-Type: application/json" `
  -d "{\"query\": \"diabetes\"}"

# 2. Expand (use ccNodeId from step 1)
curl -X POST http://127.0.0.1:8000/graph/expand `
  -H "Content-Type: application/json" `
  -d "{\"nodeType\": \"CodeableConcept\", \"context\": {\"ccNodeId\": 12345}}"
```

---

## Search Terms That Work

Use **short keywords**, not full clinical names:


| Search         | Finds                                        |
| -------------- | -------------------------------------------- |
| `diabetes`     | Diabetes, Prediabetes, ...                   |
| `lupus`        | Lupus erythematosus                          |
| `asthma`       | Asthma, Childhood asthma                     |
| `hypertension` | Hypertension                                 |
| `covid`        | COVID-19                                     |
| `arthritis`    | Rheumatoid arthritis, Osteoarthritis of knee |
| `heart`        | Heart failure, Coronary Heart Disease        |
| `pain`         | Chronic pain, Joint pain                     |
| `allergy`      | Shellfish allergy, Allergy to grass pollen   |
| `glucose`      | Glucose lab results                          |
| `blood`        | Blood Pressure, Hemoglobin                   |
| `temperature`  | Body temperature                             |


---

## Expand Router Logic

`disease_analysis/routers/graph.py` dispatches by `nodeType`:


| `nodeType`                                         | Service function                      | Returns                          |
| -------------------------------------------------- | ------------------------------------- | -------------------------------- |
| `CodeableConcept`                                  | `build_patient_group_from_cc`         | Patient count group              |
| `PatientGroup`                                     | `build_gender_filters_from_cc`        | Gender breakdown                 |
| `Gender`                                           | `build_region_filters_from_cc`        | State/region breakdown           |
| `Region`                                           | `build_patients_from_cc`              | Individual patients (max 50)     |
| `Patient`                                          | conditions + observations + allergies | Clinical nodes                   |
| `Condition` / `Observation` / `AllergyIntolerance` | `build_patient_group_from_cc`         | Patient count for linked concept |


---

## Summary


| Layer          | Detail                                                                            |
| -------------- | --------------------------------------------------------------------------------- |
| **Run**        | `uvicorn app.main:app` from `graph-db-service`                                     |
| **Database**   | Neo4j only — no MySQL tables                                                      |
| **Patients**   | `:Patient` nodes, reached via `CodeableConcept → Condition → Patient`             |
| **APIs**       | `POST /search`, `POST /graph/expand`                                              |
| **Logic**      | `search_service.py` + `expand_service.py`                                         |
| **Connection** | `db/neo4j.py` reads `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASS` from `.env`           |
| **Frontend**   | `graphviz` React app (optional) on [http://localhost:5173](http://localhost:5173) |


---

## Related Documentation

- [README.md](./README.md) — quick start and project structure

