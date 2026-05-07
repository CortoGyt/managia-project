from pydantic import BaseModel, ConfigDict, Field
from typing import Optional


class GroupCreate(BaseModel):
    name: str


class GroupDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = Field(default=None, alias="_id")
    organism_id: str
    name: str
    created_at: Optional[str] = None
