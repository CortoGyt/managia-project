from datetime import datetime, timezone

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class VideoRequest(BaseModel):
    """Schema pour les demandes de génération de vidéo."""
    model_config = ConfigDict(protected_namespaces=())
    prompt: str = Field(..., json_schema_extra={"example": "A futuristic city skyline at sunset"})
    model_id: str = Field(..., json_schema_extra={"example": "amazon/nova-reel"})
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VideoResponse(BaseModel):
    """Schema pour les données vidéo renvoyées au frontend."""
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: str = Field(alias="_id")
    prompt: str
    video_url: str | None = None
    user_email: str
    cost: float = 0.0
    tokens_in: int = 0
    modelused: str = ""
    created_at: datetime

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, value):
        """Convertit un ObjectId MongoDB en chaîne de caractères."""
        if isinstance(value, ObjectId):
            return str(value)
        return value
