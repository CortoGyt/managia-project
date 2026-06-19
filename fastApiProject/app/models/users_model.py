import re

from bson import ObjectId
from pydantic import BaseModel, Field, SecretStr, ConfigDict, field_validator
from typing import Optional, List
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)

from fastApiProject.app.core.utils import load_roles, get_default_role, ROLES_FILEPATH
from fastApiProject.app.core.validators import validate_password
from fastApiProject.app.core.constants import EMAIL_REGEX

ROLES = load_roles(ROLES_FILEPATH)
DEFAULT_ROLE = get_default_role(ROLES_FILEPATH)


class UserBase(BaseModel):
    """
    ✅ CLEANED UP User model - Phase 1 Cleanup

    CHANGES:
    - ❌ REMOVED: group_id — users NO LONGER have direct group reference

    REASON: Users can be in multiple groups (via group_db.membres[])
    This is the multi-group foundation for future features.

    MongoDB collection: users_db
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    email: str = Field(
        ...,
        description="User's email address (login identifier)",
        min_length=5,
        max_length=255
    )
    hashed_password: str = Field(..., description="Bcrypt-hashed password")
    is_active: bool = Field(True, description="Whether user account is active")
    is_configured: bool = Field(False, description="Whether user completed setup")
    roles: List[str] = Field(
        default_factory=lambda: [DEFAULT_ROLE],
        description="List of assigned roles"
    )
    organism_id: Optional[str] = Field(
        default=None,
        alias="organism",
        description="Organization ID reference"
    )
    # ❌ group_id REMOVED — See comment above

    @field_validator('organism_id', mode='before')
    def validate_organism_id(cls, value):
        """Convert MongoDB ObjectId to string"""
        logger.debug(f"[validate_organism_id] Input: {value} (type: {type(value).__name__})")
        if value is None:
            return None
        if isinstance(value, ObjectId):
            result = str(value)
            logger.debug(f"  → Converted ObjectId to: {result}")
            return result
        return value

    @field_validator('email')
    def validate_email_field(cls, value):
        """Validate email format and lowercase"""
        if not re.match(EMAIL_REGEX, value.lower()):
            raise ValueError(f"{value} is not a valid email address")
        return value.lower()

    @field_validator('roles')
    def validate_role(cls, value):
        """Validate all roles exist in ROLES config"""
        if isinstance(value, list):
            for role in value:
                if role not in ROLES:
                    raise ValueError(f"{role} is not a valid role")
        else:
            if value not in ROLES:
                raise ValueError(f"{value} is not a valid role")
        return value


class UserCreate(UserBase):
    """
    Model for user creation.
    - password is optional (defaults to "PENDING" for CSV imports)
    - User receives reset link to set their own password
    """
    hashed_password: str = "PENDING"
    password: Optional[str] = None

    @field_validator('password')
    def validate_password_field(cls, value: str) -> str:
        """Validate password meets security requirements"""
        if value is None:
            return value
        is_valid, error_message = validate_password(value)
        if not is_valid:
            raise ValueError(error_message)
        return value


class UserDisplay(UserBase):
    """
    Model for API responses.
    - Includes user ID
    - Excludes hashed_password from serialization
    """
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        serialize_by_name=True,
        json_schema_extra={
            "example": {
                "email": "john@example.com",
                "is_active": True,
                "id": "507f1f77bcf86cd799439011",
                "roles": ["Formé"],
                "organism_id": "507f1f77bcf86cd799439010"
            }
        }
    )

    hashed_password: str = Field(default="", exclude=True)
    id: Optional[str] = Field(default=None, alias="_id")

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if value is None:
            return None
        if isinstance(value, ObjectId):
            return str(value)
        return value


class UserInDB(UserBase):
    """Model for users as stored in database"""
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        json_schema_extra={
            "example": {
                "email": "john@example.com",
                "is_active": True,
                "id": "507f1f77bcf86cd799439011",
                "roles": ["Formé"],
                "hashed_password": "$2b$12$...",
                "organism_id": "507f1f77bcf86cd799439010"
            }
        }
    )

    hashed_password: SecretStr


class UserUpdate(BaseModel):
    """Model for partial user updates"""
    model_config = ConfigDict(arbitrary_types_allowed=False)

    email: Optional[str] = None
    is_active: Optional[bool] = None
    is_configured: Optional[bool] = None
    roles: Optional[List[str]] = None
    # NOTE: organism_id is immutable


class PasswordChange(BaseModel):
    """Model for password change requests"""
    old_password: str
    new_password: str
    confirm_new_password: str

    @field_validator('new_password')
    def validate_password_match(cls, value, info):
        if value != info.data.get('confirm_new_password'):
            raise ValueError('New passwords do not match')
        return value
