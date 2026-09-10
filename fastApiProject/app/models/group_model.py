from datetime import datetime, timezone

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class GroupBase(BaseModel):
    """
    COMPLETE Group model

    MongoDB collection: group_db

    Attributes:
    - name: Readable group name (e.g., "Promo 2026 - Data Science")
    - organism_id: Organization reference
    - membres: List of user IDs (strings) in this group
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255, description="Group name")
    organism_id: str = Field(..., description="Organization ID")
    membres: list[str] = Field(default_factory=list, description="List of user IDs")

    @field_validator('organism_id', mode='before')
    def validate_organism_id(cls, value):
        """Ensure organization_id is string"""
        if isinstance(value, ObjectId):
            return str(value)
        return value

    @field_validator('membres', mode='before')
    def validate_membres(cls, value):
        """Ensure all membres are strings"""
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
    """Model for creating a new group"""
    name: str = Field(..., min_length=1, description="Group name")
    organism_id: str = Field(..., description="Organization ID")


class GroupDisplay(GroupBase):
    """Model for API responses"""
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
        Attach UTC tzinfo to naive datetimes.

        tz_aware=True on the Mongo client fixes reads (GET /groups/all), but
        create_group returns the in-memory dict it just built (never re-read
        from Mongo), so its datetime.now(timezone.utc) value stays naive there
        confirmed empirically: POST /groups/create response had no 'Z',
        GET /groups/all right after did. Same fix as SessionBase.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class GroupUpdate(BaseModel):
    """Model for partial group updates"""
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
    """Model for groups as stored in database"""
    id: str | None = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
