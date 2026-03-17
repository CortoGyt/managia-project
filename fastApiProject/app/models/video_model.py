from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId

class VideoRequest(BaseModel):
    """Schéma pour la création d'une vidéo."""
    model_config = ConfigDict(protected_namespaces=())
    prompt: str = Field(..., json_schema_extra={"example": "A futuristic city skyline at sunset"})
    model_id: str = Field(..., json_schema_extra={"example": "amazon/nova-reel"})  # Requis pour la Factory
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class VideoResponse(BaseModel):
    """Schéma pour la réponse envoyée au frontend."""
    id: str = Field(alias="_id")
    prompt: str
    video_url: Optional[str] = None
    user_email: str
    cost: float = 0.0
    tokens_in: int = 0
    modelused: str = ""  # Remplace la structure complexe VideoProviderConfig
    created_at: datetime

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, value):
        """Convertit l'ObjectId de MongoDB en string."""
        if isinstance(value, ObjectId):
            return str(value)
        return value

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)