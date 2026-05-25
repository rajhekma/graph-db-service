from fastapi import APIRouter
from fastapi.responses import JSONResponse
from app.schemas.search import SearchRequest
from app.services.search_service import search_codeable_concepts

router = APIRouter(prefix="/search")

@router.options("")   
async def search_preflight():
    return JSONResponse(status_code=200)

@router.post("")
def search(req: SearchRequest):
    return search_codeable_concepts(req.query)
