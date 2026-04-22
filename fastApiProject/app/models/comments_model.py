from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, Any

class CommentModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
    )
    
    # We use Any here to avoid the pydantic_core schema complexity 
    # and handle the conversion in a validator instead.
    id: Optional[Any] = Field(None, alias="_id")
    user_email: Optional[str] = None
    titre: str = Field(..., min_length=1, max_length=100)
    rating: int = Field(..., ge=1, le=5)
    contenu: str = Field(..., min_length=1)

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, v):
        if isinstance(v, ObjectId):
            return v
        if isinstance(v, str) and ObjectId.is_valid(v):
            return ObjectId(v)
        return v

class CommentModelDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    user_email: Optional[str] = None
    titre: str
    rating: int
    contenu: str

    @field_validator('id', mode='before')
    @classmethod
    def transform_id_to_str(cls, v):
        if isinstance(v, ObjectId):
            return str(v)
        return v