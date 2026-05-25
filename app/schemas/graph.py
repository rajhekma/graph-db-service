from pydantic import BaseModel
from typing import Dict, Any

class ExpandRequest(BaseModel):
    nodeType: str
    context: Dict[str, Any]
