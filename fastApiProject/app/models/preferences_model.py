from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
from datetime import datetime


class Preference(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "organism_id": "507f1f77bcf86cd799439011",
                "allowed_models": ["mistral-small", "llama3-8b-instruct-v1:0"],
                "created_at": "2026-06-11T00:00:00Z",
                "updated_at": "2026-06-11T00:00:00Z"
            }
        }
    )

    id: Optional[str] = Field(default=None, alias="_id")
    organism_id: str  # ObjectId as string
    allowed_models: List[str]  # ["mistral-small", "gpt-4o-mini", "dall-e-3", "amazon-nova-reel-1-0"]
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed_models: List[str]
