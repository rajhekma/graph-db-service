# graph-db-service

Backend service for exploring complex healthcare relationships using a **Neo4j graph database**.

This repo contains the standalone **disease analysis / FHIR graph explorer** — search medical concepts (`CodeableConcept`) and progressively expand to patients, conditions, observations, and allergies.

Sourced from the `disease_analysis` module in [hekma_data_pipleline](https://github.com/HekmaAI/hekma_data_pipleline).

## Quick Start

```powershell
git clone -b develop https://github.com/rajhekma/graph-db-service.git
cd graph-db-service
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
# edit .env with your Neo4j credentials
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Swagger docs:** http://127.0.0.1:8000/docs

## Environment Variables

| Variable | Description |
|---|---|
| `NEO4J_URI` | Neo4j bolt URI (e.g. `bolt://localhost:7687`) |
| `NEO4J_USER` | Neo4j username |
| `NEO4J_PASS` | Neo4j password |

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/search` | Search `CodeableConcept` nodes by text |
| `POST` | `/graph/expand` | Expand graph layer (concept → patients → clinical data) |

## Example

```powershell
# Search
curl -X POST http://127.0.0.1:8000/search -H "Content-Type: application/json" -d "{\"query\": \"diabetes\"}"

# Expand
curl -X POST http://127.0.0.1:8000/graph/expand -H "Content-Type: application/json" -d "{\"nodeType\": \"CodeableConcept\", \"context\": {\"ccNodeId\": 12345}}"
```

## Documentation

See [disease_analysis.md](./disease_analysis.md) for the full technical reference — graph model, Cypher queries, step-by-step expansion flow, and search tips.

## Project Structure

```
graph-db-service/
├── app/
│   ├── main.py              # FastAPI entry point
│   ├── config.py            # Environment config
│   ├── db/neo4j.py          # Neo4j driver
│   ├── routers/             # /search, /graph/expand
│   ├── schemas/             # Request models
│   └── services/            # Cypher query logic
├── disease_analysis.md      # Full technical docs
├── requirements.txt
└── .env.example
```
