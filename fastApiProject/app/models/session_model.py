from typing import List, Optional
from datetime import datetime, timedelta
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId
from email_validator import validate_email, EmailNotValidError


class SessionBase(BaseModel):
    """
    Base model for session data.

    Attributes:
        session_name: Name of the session.
        description: Optional description of the session.
        start_time: Session start time.
        end_time: Session end time. Defaults to start_time + 2 hours if not provided.
        formateur_name: Display name of the trainer.
        formateur_id: ObjectId of the trainer (reference to users collection).
        participants: List of participant ObjectIds (reference to users collection).
        emails: List of participant emails (for display / backwards compatibility).
        organization_id: ID of the organisation associated with the session.
        group_id: ID of the group associated with the session.
    """

    session_name: str
    description: Optional[str] = None
    start_time: datetime
    end_time: Optional[datetime] = None
    formateur_name: str
    formateur_id: Optional[str] = None
    participants: Optional[List[str]] = None
    emails: Optional[List[str]] = None
    organization_id: Optional[str] = None
    group_id: Optional[str] = None

    @field_validator('end_time', mode='before')
    def set_default_end_time(cls, v, info):
        return v or (info.data.get('start_time') + timedelta(hours=2) if info.data.get('start_time') else None)

    @field_validator('participants', mode='before')
    def validate_participant_id(cls, value):
        """Validates that each participant ID is a non-empty string."""
        if isinstance(value, list):
            for v in value:
                if not v or not isinstance(v, str):
                    raise ValueError(f"{v} doit être un string (ObjectId)")
        return value

    @field_validator('emails', mode='before')
    def validate_email(cls, value):
        """Validates that each email address has a correct format."""
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if isinstance(value, list):
            for v in value:
                if not re.match(email_regex, v):
                    raise ValueError(f"{v} n'est pas une adresse email valide")
        return value


class SessionDisplay(SessionBase):
    """
    Session model for API responses. Extends SessionBase with the document ID.
    The 'id' field is aliased to '_id' to align with the MongoDB document structure.
    """
    id: str = Field(default="", alias="_id")

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """Converts a MongoDB ObjectId to string."""
        if isinstance(value, ObjectId):
            return str(value)
        return value


class SessionUpdate(BaseModel):
    """
    Model for partial session updates. All fields are optional.
    """
    description: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    formateur_name: Optional[str] = None
    formateur_id: Optional[str] = None
    participants: Optional[List[str]] = None
    emails: Optional[List[str]] = None
    organization_id: Optional[str] = None
    group_id: Optional[str] = None

    @field_validator('participants', mode='before')
    def validate_participant_id(cls, value):
        """Validates that each participant ID is a non-empty string."""
        if isinstance(value, list):
            for v in value:
                if not v or not isinstance(v, str):
                    raise ValueError(f"{v} doit être un string (ObjectId)")
        return value

    @field_validator('emails', mode='before')
    def validate_email_in_update(cls, value):
        """Validates that each email address has a correct format."""
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if isinstance(value, list):
            for v in value:
                if not re.match(email_regex, v):
                    raise ValueError(f"{v} n'est pas une adresse email valide")
        return value

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_schema_extra={
            "example": {
                "participants": ["507f1f77bcf86cd799439011", "507f1f77bcf86cd799439012"],
                "description": "A beginner's session on the basics of AI and machine learning.",
                "start_time": datetime.now(),
                "end_time": datetime.now() + timedelta(hours=24),
                "formateur_name": "John Doe",
                "formateur_id": "507f1f77bcf86cd799439010"
            }
        }
    )
