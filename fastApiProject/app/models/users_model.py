import re

from bson import ObjectId
from pydantic import BaseModel, Field, SecretStr, ConfigDict, model_validator, field_validator
from typing import Optional, List
from app.core.logger import get_logger

logger = get_logger(__name__)

from app.core.utils import load_roles, get_default_role, ROLES_FILEPATH
from app.core.validators import validate_password
from app.core.constants import EMAIL_REGEX

ROLES = load_roles(ROLES_FILEPATH)
DEFAULT_ROLE = get_default_role(ROLES_FILEPATH)


class UserBase(BaseModel):
    """
    Base model for user data. Contains fields common to all user models.
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    email: str = Field(..., description="User's email address (used as login identifier)")
    hashed_password: str = Field(..., description="Bcrypt-hashed password")
    is_active: bool = Field(True, description="Whether the user account is active")
    is_configured: bool = Field(False, description="Whether the user has completed account setup")
    roles: List[str] = Field(default_factory=lambda: [DEFAULT_ROLE], description="List of roles assigned to the user")
    organism_id: Optional[str] = Field(default=None, alias="organism", description="ID of the organisation the user belongs to")
    group_id: Optional[str] = Field(None, description="ID of the group within the organisation (used for Formateur access control)")

    @field_validator('organism_id', mode='before')
    def validate_organism_id(cls, value):
        """
        Converts a MongoDB ObjectId to string for API responses.
        """
        logger.debug(f"🔍 [validate_organism_id] Input value: {value} (type: {type(value).__name__})")
        if value is None:
            logger.debug("  → Returning None")
            return None
        if isinstance(value, ObjectId):
            result = str(value)
            logger.debug(f"  → Converted ObjectId to string: {result}")
            return result
        logger.debug(f"  → Returning as-is: {value}")
        return value

    @field_validator('group_id', mode='before')
    def validate_group_id(cls, value):
        """
        Converts a MongoDB ObjectId to string for API responses.
        """
        logger.debug(f"🔍 [validate_group_id] Input value: {value} (type: {type(value).__name__})")
        if value is None:
            logger.debug("  → Returning None")
            return None
        if isinstance(value, ObjectId):
            result = str(value)
            logger.debug(f"  → Converted ObjectId to string: {result}")
            return result
        logger.debug(f"  → Returning as-is: {value}")
        return value

    @field_validator('email')
    def validate_email_field(cls, value):
        """
        Validates that the email address is in a correct format.
        Returns the email lowercased.
        """
        if not re.match(EMAIL_REGEX, value.lower()):
            raise ValueError(f"{value} is not a valid email address")
        return value.lower()

    @field_validator('roles')
    def validate_role(cls, value):
        """
        Validates that all roles are valid roles defined in auth_roles.json.
        """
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
    Model for user creation. Password is optional — when omitted the user is
    created with status PENDING and must set their password via the reset link.
    hashed_password defaults to 'PENDING' for all new users.
    """
    hashed_password: str = "PENDING"  # Default to PENDING - will be set for all new users
    password: Optional[str] = None

    @field_validator('password')
    def validate_password_field(cls, value: str) -> str:
        """
        Validates that the password meets security requirements.
        Returns the validated plain-text password (hashing happens in CRUD).
        """
        if value is None:
            return value
        is_valid, error_message = validate_password(value)
        if not is_valid:
            raise ValueError(error_message)
        return value


class UserDisplay(UserBase):
    """
    Model for displaying user information in API responses. Includes the user ID.
    hashed_password is excluded from serialization.
    """
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        serialize_by_name=True,  # ← Use field names, not aliases, in JSON output
        json_schema_extra={
            "example": {
                "email": "johndoe@example.com",
                "is_active": False,
                "id": "507f1f77bcf86cd799439011",
                "roles": ["SuperAdmin"]
            }
        }
    )

    # exclude=True = hashed_password never serialized in API responses
    hashed_password: str = Field(default="", exclude=True)

    id: Optional[str] = Field(default=None, alias="_id")

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """
        Converts a MongoDB ObjectId to string for API responses.
        """
        if value is None:
            return None
        if isinstance(value, ObjectId):
            return str(value)
        return value


class UserInDB(UserBase):
    """
    Model for users as stored in the database. Includes the hashed password as SecretStr.
    """
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        json_schema_extra={
            "example": {
                "email": " email@mail.fr",
                "is_active": False,
                "id": "507f1f77bcf86cd799439011",
                "roles": ["SuperAdmin"],
                "hashed_password": "hashed_password_here",
                "organism_id" : "Isen Ouest"
            },
            "title": "UserInDB"
        }
    )

    hashed_password: SecretStr


class UserUpdate(BaseModel):
    """
    Model for partial user updates. All fields are optional.
    """
    model_config = ConfigDict(arbitrary_types_allowed=False)

    email: Optional[str] = None
    is_active: Optional[bool] = None
    roles: Optional[list] = None
    group_id: Optional[str] = None


class PasswordChange(BaseModel):
    old_password: str
    new_password: str
    confirm_new_password: str

    @field_validator('new_password')
    def validate_new_password(cls, value, info):
        if value != info.data.get('confirm_new_password'):
            raise ValueError('Passwords do not match')
        return value
