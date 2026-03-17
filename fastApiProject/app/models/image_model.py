from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId

class ImageRequest(BaseModel):
    """Schéma pour la création d'une image."""
    model_config = ConfigDict(protected_namespaces=())
    prompt: str = Field(..., json_schema_extra={"example": "A futuristic city skyline at sunset"})
    model_id: str = Field(..., json_schema_extra={"example": "dall-e-3"})  # Nécessaire pour factory.create()
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ImageResponse(BaseModel):
    """Schéma pour la réponse envoyée au frontend."""
    model_config = ConfigDict(
        populate_by_name=True,  # Permet de créer l'objet avec 'id' OU '_id'
        from_attributes=True    # Permet de lire les données même si c'est un objet (ORM)
    )
    id: str = Field(alias="_id")
    prompt: str
    image_url: str
    user_email: str
    cost: float
    tokens_in: int = 0
    modelused: str = ""
    created_at: Optional[datetime]

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, value):
        """Convertit l'ObjectId de MongoDB en string."""
        if isinstance(value, ObjectId):
            return str(value)
        return value
