from typing import List, Optional
from datetime import datetime, timedelta, timezone
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from bson import ObjectId


class SessionBase(BaseModel):
    """
    REFACTORED Session model - Phase 1b Update

    CHANGES (from previous version):
    - REMOVED: participants (List[str]) - derive from group_id instead
    - REMOVED: emails (List[str]) - derive from group_id instead
    - REINTRODUCED: formateur_id (str) - reference to user._id (required on creation)
    - UPDATED: formateur_name now Optional, server-side derived from formateur_id user record
    - ADDED: group_id (required) - single link to group with all members
    - ADDED: status ("En cours" / "Terminé") - track session lifecycle
    - UPDATED: end_time now REQUIRED (user-set, not auto-derived), server validates end_time > start_time
    - ADDED: source_template_id (optional) - reference to SessionTemplate if cloned (immutable)

    MongoDB collection: session_db

    IMMUTABLE FIELDS (after creation):
    - session_name
    - group_id
    - formateur_id
    - formateur_name (frozen at creation time)
    - organization_id
    - start_time
    - end_time (frozen at creation time)
    - model_allocation (frozen at creation time)
    - source_template_id (frozen at creation time)
    """
    model_config = ConfigDict(protected_namespaces=())

    session_name: str = Field(..., min_length=1, description="Session name")
    description: Optional[str] = Field(None, description="Optional session description")
    start_time: datetime = Field(..., description="Session start timestamp")
    end_time: datetime = Field(..., description="Session end timestamp (must be > start_time)")
    formateur_id: str = Field(..., description="Reference to user._id (Formateur role required)")
    formateur_name: Optional[str] = Field(None, description="Cached trainer display name (server-derived from formateur_id)")
    organization_id: str = Field(..., description="Organization ID")
    group_id: str = Field(..., description="Group ID linking to group_db.membres")
    model_allocation: List[str] = Field(
        default_factory=list,
        description="AI model IDs allocated to this session (cumulative across overlapping sessions)"
    )
    source_template_id: Optional[str] = Field(
        None,
        description="Reference to SessionTemplate._id if cloned from a template (immutable)"
    )
    status: str = Field(
        default="En cours",
        pattern="^(En cours|Terminé)$",
        description="Session status: 'En cours' or 'Terminé'"
    )

    @field_validator('group_id')
    def validate_group_id(cls, value):
        """group_id must be non-empty string"""
        if not value or not isinstance(value, str):
            raise ValueError("group_id must be non-empty string")
        return value

    @field_validator('status')
    def validate_status(cls, value):
        """Status must be either 'En cours' or 'Terminé'"""
        if value not in ["En cours", "Terminé"]:
            raise ValueError("Status must be 'En cours' or 'Terminé'")
        return value

    @field_validator('start_time', 'end_time')
    def ensure_utc_tzinfo(cls, value):
        """
        Attach UTC tzinfo to naive datetimes.

        MongoDB (pymongo, not tz_aware) returns naive datetimes on read, even
        though the stored instant is UTC. Without this, Pydantic serializes
        them with no timezone marker, and the frontend's new Date(...) then
        misreads the string as local time instead of UTC a confirmed
        display offset bug (e.g. 11:30 entered, 9:30 shown).
        Incoming values from JSON already carry a 'Z'/offset and parse as
        tz-aware, so this is a no-op on creation and only matters on read.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @model_validator(mode='after')
    def validate_end_time_after_start_time(self):
        """end_time must be strictly after start_time"""
        if self.end_time and self.start_time:
            if self.end_time <= self.start_time:
                raise ValueError(f"end_time ({self.end_time}) must be strictly after start_time ({self.start_time})")
        return self


class SessionCreate(SessionBase):
    """Model for creating a new session"""
    pass


class SessionDisplay(SessionBase):
    """Model for API responses - includes _id, with optional legacy fields for backward compatibility"""
    id: str = Field(default="", alias="_id")

    # Override required fields to Optional for backward compatibility with legacy documents
    formateur_id: Optional[str] = Field(None, description="Reference to user._id (Formateur role required)")
    end_time: Optional[datetime] = Field(None, description="Session end timestamp (must be > start_time)")

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """Convert MongoDB ObjectId to string"""
        if isinstance(value, ObjectId):
            return str(value)
        return value or ""


class SessionUpdate(BaseModel):
    """Model for partial session updates - all fields optional"""
    model_config = ConfigDict(extra='forbid', arbitrary_types_allowed=True)

    description: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    status: Optional[str] = Field(None, pattern="^(En cours|Terminé)$")

    # NOTE: These fields are IMMUTABLE after creation (not fields on this model)
    # - session_name
    # - group_id
    # - formateur_id
    # - formateur_name
    # - organization_id
    # - model_allocation
    # - source_template_id


class SessionInDB(SessionBase):
    """Model for sessions in database with timestamps"""
    id: Optional[str] = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
