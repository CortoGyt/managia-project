from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from typing import Optional, Literal
from datetime import datetime, timezone
from app.core.validators import validate_password


class AdminAssignmentLink(BaseModel):
    """Link existing admin to organisation."""
    mode: Literal["link_existing"]
    admin_user_id: str = Field(..., description="ObjectId of existing admin user")


class AdminAssignmentCreate(BaseModel):
    """Create new admin for organisation."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "mode": "create_new",
                "email": "admin@example.com",
                "prenom": "Jean",
                "nom": "Dupont"
            }
        }
    )
    mode: Literal["create_new"]
    email: EmailStr
    password: Optional[str] = None
    prenom: str = Field(..., description="Admin's first name (required)")
    nom: str = Field(..., description="Admin's last name (required)")

    def validate_password_strength(self):
        """Validate password meets security requirements."""
        if not self.password:
            return
        is_valid, error_message = validate_password(self.password)
        if not is_valid:
            raise ValueError(error_message)


class AdminAssignmentNone(BaseModel):
    """No admin assignment."""
    mode: Literal["none"]


# Union type for admin assignment
AdminAssignment = AdminAssignmentLink | AdminAssignmentCreate | AdminAssignmentNone


class AdminDisplay(BaseModel):
    """Display admin user info linked to organisation."""
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    email: str
    prenom: Optional[str] = None
    nom: Optional[str] = None
    is_active: bool
    is_primary: Optional[bool] = None
    created_at: Optional[datetime] = None

    @field_validator('created_at')
    def ensure_utc_tzinfo(cls, value):
        """
        Attach UTC tzinfo to naive datetimes — same fix as GroupDisplay/
        SessionBase/SessionTemplateDisplay. Confirmed via users_crud.py
        writing datetime.utcnow() naive.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
