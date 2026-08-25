from bson import ObjectId
from pydantic import BaseModel, Field, ConfigDict, GetJsonSchemaHandler, field_validator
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
            ])
        )

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema, handler):
        # For OpenAPI/JSON Schema generation
        return {'type': 'string'}

class CommentModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
    )

    id: Optional[PyObjectId] = Field(None, alias="_id")
    user_email: Optional[str] = Field(None, description="Email of the user who wrote the comment")
    organism_id: str = Field(..., description="Organization ID")
    titre: str = Field(..., min_length=1, max_length=100, description="Comment title")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 (lowest) to 5 (highest)")
    contenu: str = Field(..., min_length=1, description="Body of the comment")

    @field_validator('organism_id', mode='before')
    def validate_organism_id(cls, value):
        """Ensure organism_id is string"""
        if isinstance(value, ObjectId):
            return str(value)
        return value


class CommentModelDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", description="MongoDB document ID")
    user_email: Optional[str] = Field(None, description="Email of the comment author")
    organism_id: str = Field(..., description="Organization ID")
    titre: str = Field(..., description="Comment title")
    rating: int = Field(..., description="Rating from 1 to 5")
    contenu: str = Field(..., description="Body of the comment")

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
