from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId

class ImageRequest(BaseModel):
    """Schema for image generation requests."""
    model_config = ConfigDict(protected_namespaces=())
    prompt: str = Field(..., json_schema_extra={"example": "A futuristic city skyline at sunset"})
    model_id: str = Field(..., json_schema_extra={"example": "dall-e-3"})
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ImageResponse(BaseModel):
    """Schema for image data returned to the frontend."""
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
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
        """Converts a MongoDB ObjectId to string."""
        if isinstance(value, ObjectId):
            return str(value)
        return value
