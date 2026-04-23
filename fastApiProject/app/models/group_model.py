from pydantic import BaseModel
from typing import Optional

class GroupCreate(BaseModel):
    name: str

class GroupDisplay(BaseModel):
    _id: str
    organism_id: str
    name: str
    created_at: Optional[str] = None
