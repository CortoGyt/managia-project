from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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

    id: str | None = Field(default=None, alias="_id")
    organism_id: str  # ObjectId en string
    allowed_models: list[str]  # ["mistral-small", "gpt-4o-mini", "dall-e-3", "amazon-nova-reel-1-0"]
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed_models: list[str]
