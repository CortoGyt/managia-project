from bson import ObjectId
from pydantic import BaseModel, Field, SecretStr, ConfigDict, field_validator, EmailStr
from typing import Optional, List
from app.core.logger import get_logger

logger = get_logger(__name__)

from app.core.utils import load_roles, get_default_role, ROLES_FILEPATH
from app.core.validators import validate_password

ROLES = load_roles(ROLES_FILEPATH)
DEFAULT_ROLE = get_default_role(ROLES_FILEPATH)


class UserBase(BaseModel):
    """
    CLEANED UP User model - Phase 1 Cleanup

    CHANGES:
    - [ERROR] REMOVED: group_id users NO LONGER have direct group reference

    REASON: Users can be in multiple groups (via group_db.membres[])
    This is the multi-group foundation for future features.

    MongoDB collection: users_db
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    email: EmailStr = Field(
        ...,
        description="User's email address (login identifier)",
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
    prenom: str = Field(
        ...,
        description="User's first name (required)"
    )
    nom: str = Field(
        ...,
        description="User's last name (required)"
    )
    matricule: str = Field(
        ...,
        description="Unique user matricule (server-generated, format: ORG_CODE-INITIALS-###)"
    )
    # [ERROR] group_id REMOVED — See comment above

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
    - matricule is optional at input (None), will be server-generated in UserCRUD.create_user()
    - User receives reset link to set their own password
    """
    hashed_password: str = "PENDING"
    password: Optional[str] = None
    matricule: Optional[str] = None  # Override to make not required at construction; server-generated only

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
    - matricule is optional (handles legacy users without matricule field)
    - prenom and nom are optional (handles legacy users without name fields)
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
    prenom: Optional[str] = None
    nom: Optional[str] = None
    matricule: Optional[str] = None

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if value is None:
            return None
        if isinstance(value, ObjectId):
            return str(value)
        return value


class UserDisplayEnhanced(UserDisplay):
    """
    Enhanced user response model with organization and group details.
    Used for user management pages where additional context is needed.

    Extends UserDisplay with:
    - organism_name: Human-readable organization name
    - group_names: List of human-readable group names (user can be in multiple groups)
    """
    organism_name: Optional[str] = Field(
        default=None,
        description="Organization name (from organismes collection)"
    )
    group_names: List[str] = Field(
        default_factory=list,
        description="List of group names user belongs to (from group_db collection)"
    )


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
    model_config = ConfigDict(extra='forbid', arbitrary_types_allowed=False)

    email: Optional[str] = None
    is_active: Optional[bool] = None
    is_configured: Optional[bool] = None
    roles: Optional[List[str]] = None
    # NOTE: organism_id, matricule, and id are immutable (not fields on this model)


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
