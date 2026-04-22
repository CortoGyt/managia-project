from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict, GetJsonSchemaHandler
from pydantic_core import core_schema
from typing import Optional, Any

class PyObjectId(ObjectId):
    """
    Custom type to handle MongoDB ObjectId validation and serialization in Pydantic 2.
    """
    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetJsonSchemaHandler
    ) -> core_schema.CoreSchema:
        return core_schema.json_or_python_schema(
            json_schema=core_schema.str_schema(),
            python_schema=core_schema.union_schema([
                core_schema.is_instance_schema(ObjectId),
                core_schema.chain_schema([
                    core_schema.str_schema(),
                    core_schema.no_info_plain_validator_function(cls),
                ]),
            ]),
            serialization=core_schema.plain_serializer_function(lambda x: str(x)),
        )

class CommentModel(BaseModel):
    # populate_by_name allows us to use 'id' in Python but '_id' in the database
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
    )
    
    id: Optional[PyObjectId] = Field(None, alias="_id")
    user_email: Optional[str] = None
    titre: str = Field(..., min_length=1, max_length=100)
    rating: int = Field(..., ge=1, le=5)
    contenu: str = Field(..., min_length=1)


class CommentModelDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    # In the display model, we force it to be a string
    id: str = Field(..., alias="_id")
    user_email: Optional[str] = None
    titre: str
    rating: int
    contenu: str

    @classmethod
    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value