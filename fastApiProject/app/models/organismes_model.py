from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional


class Organisme(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = Field(default=None, alias="_id")
    nom: str
    adresse: str
    ville: str
    code_postal: str
    contact: EmailStr
    created_at: Optional[str] = None


class OrganismeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nom: Optional[str] = None
    adresse: Optional[str] = None
    ville: Optional[str] = None
    code_postal: Optional[str] = None
    contact: Optional[EmailStr] = None
