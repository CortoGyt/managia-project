from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from datetime import datetime


class Preference(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = Field(default=None, alias="_id")
    organism_id: str  # ObjectId as string
    allowed_models: List[str]  # ["mistral", "gemini", "dall-e-3"]
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        json_schema_extra = {
            "example": {
                "organism_id": "507f1f77bcf86cd799439011",
                "allowed_models": ["mistral", "gemini"],
                "created_at": "2026-06-11T00:00:00Z",
                "updated_at": "2026-06-11T00:00:00Z"
            }
        }


class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed_models: List[str]
