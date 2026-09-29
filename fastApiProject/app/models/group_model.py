from datetime import datetime, timezone

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class GroupBase(BaseModel):
    """
    COMPLETE Group model

    MongoDB collection: group_db

    Attributes:
    - nom: Nom lisible du groupe (par exemple, "Promo 2026 - Data Science")
    - organism_id: Référence de l'organisation
    - membres: Liste des identifiants d'utilisateurs (chaînes) dans ce groupe
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255, description="Group name")
    organism_id: str = Field(..., description="Organization ID")
    membres: list[str] = Field(default_factory=list, description="List of user IDs")

    @field_validator('organism_id', mode='before')
    def validate_organism_id(cls, value):
        """Assure que organization_id est une string"""
        if isinstance(value, ObjectId):
            return str(value)
        return value

    @field_validator('membres', mode='before')
    def validate_membres(cls, value):
        """Assure que tous les membres sont des strings"""
        if value is None:
            return []
        if isinstance(value, list):
            result = []
            for m in value:
                if isinstance(m, ObjectId):
                    result.append(str(m))
                else:
                    result.append(m)
            return result
        return value


class GroupCreate(BaseModel):
    """Modèle pour créer un nouveau groupe"""
    name: str = Field(..., min_length=1, description="Group name")
    organism_id: str = Field(..., description="Organization ID")


class GroupDisplay(GroupBase):
    """Modèle pour les réponses de l'API"""
    id: str | None = Field(default=None, alias="_id")
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value

    @field_validator('created_at', 'updated_at')
    def ensure_utc_tzinfo(cls, value):
        """
        Attache le tzinfo UTC aux datetimes naïfs.

        tz_aware=True sur le client Mongo corrige les lectures (GET /groups/all), mais
        create_group renvoie le dict en mémoire qu'il vient de construire (jamais relu
        depuis Mongo), donc sa valeur datetime.now(timezone.utc) reste naïve là-bas
        confirmé empiriquement : la réponse POST /groups/create n'avait pas de 'Z',
        GET /groups/all juste après l'avait. Même correction que SessionBase.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class GroupUpdate(BaseModel):
    """Modèle pour les mises à jour partielles d'un groupe"""
    model_config = ConfigDict(extra='forbid')

    name: str | None = Field(None, min_length=1)
    membres: list[str] | None = None

    @field_validator('membres', mode='before')
    def validate_membres(cls, value):
        if value is None:
            return None
        if isinstance(value, list):
            result = []
            for m in value:
                if isinstance(m, ObjectId):
                    result.append(str(m))
                else:
                    result.append(m)
            return result
        return value


class GroupInDB(GroupBase):
    """Modèle pour les groupes tels qu'ils sont stockés dans la base de données"""
    id: str | None = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
