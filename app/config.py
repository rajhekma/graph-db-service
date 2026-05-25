import os
from dotenv import load_dotenv

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASS", "password")

MAX_SEARCH_RESULTS = int(os.getenv("MAX_SEARCH_RESULTS", "10000"))
MAX_PATIENT_RESULTS = int(os.getenv("MAX_PATIENT_RESULTS", "10000"))
