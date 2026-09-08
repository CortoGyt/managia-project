from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from app.models.admin_assignment_model import AdminAssignment


class Organisme(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = Field(default=None, alias="_id")
    nom: str
    adresse: str
    ville: str
    code_postal: str
    contact: EmailStr
    org_code: str = Field(
        ...,
        description="Unique organization code for matricule generation (e.g., ISEN, ESTACA)"
    )
    created_at: Optional[datetime] = None
    admin_ids: Optional[List[str]] = Field(default_factory=list, description="List of admin user IDs linked to this organisation")
    primary_admin_id: Optional[str] = Field(default=None, description="ObjectId of the primary admin for this organisation")


class OrganismeCreate(BaseModel):
    """Organisme creation with optional admin assignment."""
    model_config = ConfigDict(populate_by_name=True)

    nom: str
    adresse: str
    ville: str
    code_postal: str
    contact: EmailStr
    org_code: str = Field(
        ...,
        description="Unique organization code for matricule generation (e.g., ISEN, ESTACA)"
    )
    admin_assignment: Optional[AdminAssignment] = Field(default=None, description="Optional admin assignment config")


class OrganismeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nom: Optional[str] = None
    adresse: Optional[str] = None
    ville: Optional[str] = None
    code_postal: Optional[str] = None
    contact: Optional[EmailStr] = None
    org_code: Optional[str] = None
    admin_ids: Optional[List[str]] = None
    primary_admin_id: Optional[str] = None
