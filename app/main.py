from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import search, graph

app = FastAPI(
    title="Graph DB Service",
    description="FHIR graph explorer — search CodeableConcepts and expand patient relationships in Neo4j",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(search.router, tags=["SEARCH"])
app.include_router(graph.router, tags=["GRAPH"])


@app.get("/health")
def health():
    return {"status": "ok"}
