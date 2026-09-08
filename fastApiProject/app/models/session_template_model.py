from typing import List, Optional
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId


class TemplateType(str, Enum):
    """Session template types"""
    VIDEO_COURSE = "video_course"
    TEXT_COURSE = "text_course"
    IMAGE_COURSE = "image_course"


class SessionTemplateBase(BaseModel):
    """
    SessionTemplate model - reusable session blueprint

    DESIGN:
    - Standalone entity, NOT a Session variant
    - Stores only reusable, non-instance parts: type, model_allocation, default_duration, org
    - NO instance-specific fields: group_id, formateur_id, start_time, end_time
    - Templates become Sessions later via separate "clone" action (future phase)

    IMMUTABLE FIELDS (after creation):
    - template_type
    - name
    - organization_id

    MongoDB collection: session_templates_db
    """
    model_config = ConfigDict(protected_namespaces=())

    name: str = Field(..., min_length=1, max_length=255, description="Template name (unique per org)")
    description: Optional[str] = Field(None, max_length=1000, description="Optional template description")
    template_type: TemplateType = Field(..., description="Template type: video_course or text_course")
    model_allocation: List[str] = Field(
        default_factory=list,
        description="AI model IDs allocated to sessions created from this template"
    )
    default_duration: int = Field(
        ...,
        gt=0,
        description="Default session duration in minutes (must be > 0)"
    )
    organization_id: Optional[str] = Field(
        None,
        description="Organization ID: null=global template (all orgs), string=private to org"
    )


class SessionTemplateCreate(SessionTemplateBase):
    """Model for creating a new template"""
    pass


class SessionTemplateDisplay(SessionTemplateBase):
    """Model for API responses - includes _id and timestamps"""
    id: str = Field(default="", alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """Convert MongoDB ObjectId to string"""
        if isinstance(value, ObjectId):
            return str(value)
        return value or ""

    @field_validator('created_at', 'updated_at')
    def ensure_utc_tzinfo(cls, value):
        """
        Attach UTC tzinfo to naive datetimes — same fix as GroupDisplay/SessionBase.
        Covers the create-response case where the in-memory dict (built with
        datetime.utcnow()) is returned directly without a Mongo read round-trip,
        which tz_aware=True on the client alone does not fix.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class SessionTemplateUpdate(BaseModel):
    """Model for partial template updates - all fields optional except immutables"""
    model_config = ConfigDict(extra='forbid', arbitrary_types_allowed=True, protected_namespaces=())

    description: Optional[str] = Field(None, max_length=1000)
    model_allocation: Optional[List[str]] = None
    default_duration: Optional[int] = Field(None, gt=0)

    # NOTE: These fields are IMMUTABLE after creation and will be rejected if sent:
    # - name
    # - template_type
    # - organization_id


class SessionTemplateInDB(SessionTemplateBase):
    """Model for templates in database with timestamps"""
    id: Optional[str] = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value


class CloneSessionTemplateRequest(BaseModel):
    """
    Request payload for cloning a SessionTemplate into a Session.

    DESIGN:
    - template_id: from URL path
    - group_id: instance-specific group
    - formateur_id: instance-specific trainer (must have Formateur role)
    - start_time: instance-specific start timestamp
    - end_time: (optional) instance-specific end timestamp; if None, derive from start_time + template.default_duration
    - session_name: (optional) name for the cloned session; if None, use template name
    - description: (optional) override template description or leave None

    VALIDATION:
    - All fields required except end_time, session_name, description
    - start_time must be valid datetime
    - If end_time provided, must be > start_time (validated in service layer)
    - group_id and formateur_id validated by create_session service
    """
    group_id: str = Field(..., min_length=1, description="Group ID for the cloned session")
    formateur_id: str = Field(..., min_length=1, description="Trainer ID (must have Formateur role)")
    start_time: datetime = Field(..., description="Session start timestamp")
    end_time: Optional[datetime] = Field(
        None,
        description="Session end timestamp (must be > start_time); if None, derived from start_time + template.default_duration"
    )
    session_name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=255,
        description="Name for cloned session; if None, uses template name"
    )
    description: Optional[str] = Field(
        None,
        max_length=1000,
        description="Optional description override; if None, uses template description"
    )
