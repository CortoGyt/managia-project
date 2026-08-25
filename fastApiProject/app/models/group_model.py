from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId


class GroupBase(BaseModel):
    """
    ✅ COMPLETE Group model

    MongoDB collection: group_db

    Attributes:
    - name: Readable group name (e.g., "Promo 2026 - Data Science")
    - organism_id: Organization reference
    - membres: List of user IDs (strings) in this group
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255, description="Group name")
    organism_id: str = Field(..., description="Organization ID")
    membres: List[str] = Field(default_factory=list, description="List of user IDs")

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
            return [str(m) if isinstance(m, ObjectId) else m for m in value]
        return value


class GroupCreate(BaseModel):
    """Model for creating a new group"""
    name: str = Field(..., min_length=1, description="Group name")
    organism_id: str = Field(..., description="Organization ID")


class GroupDisplay(GroupBase):
    """Model for API responses"""
    id: Optional[str] = Field(default=None, alias="_id")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value


class GroupUpdate(BaseModel):
    """Model for partial group updates"""
    model_config = ConfigDict(extra='forbid')

    name: Optional[str] = Field(None, min_length=1)
    membres: Optional[List[str]] = None

    @field_validator('membres', mode='before')
    def validate_membres(cls, value):
        if value is None:
            return None
        if isinstance(value, list):
            return [str(m) if isinstance(m, ObjectId) else m for m in value]
        return value


class GroupInDB(GroupBase):
    """Model for groups as stored in database"""
    id: Optional[str] = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
