from bson import ObjectId
from pydantic import BaseModel, field_validator, ConfigDict, Field
from typing import Optional, Any
from pydantic import Field


class CommentModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True, 
        arbitrary_types_allowed=True,
        json_encoders={ObjectId: str}
    )
    
    user_email: Optional[str] = None
    titre: str = Field(..., min_length=1, max_length=100)
    # ge=1 (Greater than or equal to 1), le=5 (Less than or equal to 5)
    rating: int = Field(..., ge=1, le=5) 
    contenu: str = Field(..., min_length=1)
    
    # Using alias allows us to handle MongoDB's _id seamlessly
    id: Optional[Any] = Field(None, alias="_id")


class CommentModelDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    user_email: Optional[str] = None
    titre: str
    rating: int
    contenu: str

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, value):
        """
        Converts MongoDB ObjectId to string for the API response.
        """
        if isinstance(value, ObjectId):
            return str(value)
        return value