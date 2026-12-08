from datetime import datetime, timezone

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ImageRequest(BaseModel):
    """Schema pour les requêtes de génération d'images."""
    model_config = ConfigDict(protected_namespaces=())
    prompt: str = Field(..., json_schema_extra={"example": "A futuristic city skyline at sunset"})
    model_id: str = Field(..., json_schema_extra={"example": "dall-e-3"})
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ImageResponse(BaseModel):
    """Schema pour les données d'image renvoyées au frontend."""
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )
    id: str = Field(alias="_id")
    prompt: str
    image_url: str
    user_email: str
    cost: float = 0.0
    tokens_in: int = 0
    modelused: str = ""
    created_at: datetime | None = None

    @field_validator('id', mode='before')
    @classmethod
    def valider_id(cls, value):
        """Convertit un ObjectId MongoDB en chaîne."""
        if isinstance(value, ObjectId):
            return str(value)
        return value
