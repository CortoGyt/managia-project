from datetime import datetime
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, GetJsonSchemaHandler, field_validator
from pydantic_core import core_schema


class PyObjectId(ObjectId):
    """
    Type personnalisé pour gérer la validation et la sérialisation de l'ObjectId MongoDB dans Pydantic 2.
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
        # Pour la génération du schéma OpenAPI/JSON
        return {'type': 'string'}

class CommentModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
    )

    id: PyObjectId | None = Field(None, alias="_id")
    user_email: str | None = Field(None, description="Email de l'utilisateur ayant écrit le commentaire")
    organism_id: str = Field(..., description="ID de l'organisme")
    titre: str = Field(..., min_length=1, max_length=100, description="Titre du commentaire")
    rating: int = Field(..., ge=1, le=5, description="Note de 1 (la plus basse) à 5 (la plus haute)")
    contenu: str = Field(..., min_length=1, description="Corps du commentaire")
    created_at: datetime | None = Field(None, description="Date de création (absente sur les anciens commentaires)")

    @field_validator('organism_id', mode='before')
    def valider_id_organisme(cls, value):
        """S'assure que organism_id est une chaîne"""
        if isinstance(value, ObjectId):
            return str(value)
        return value


class CommentModelDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", description="ID du document MongoDB")
    user_email: str | None = Field(None, description="Email de l'auteur du commentaire")
    organism_id: str = Field(..., description="ID de l'organisme")
    titre: str = Field(..., description="Titre du commentaire")
    rating: int = Field(..., description="Note de 1 à 5")
    contenu: str = Field(..., description="Corps du commentaire")
    created_at: datetime | None = Field(None, description="Date de création (absente sur les anciens commentaires)")

    @field_validator('id', mode='before')
    @classmethod
    def valider_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
