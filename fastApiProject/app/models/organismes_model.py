from pydantic import BaseModel, EmailStr
from typing import Optional


class Organisme(BaseModel):
    _id: str
    nom: str
    adresse: str
    ville: str
    code_postal: str
    contact: EmailStr  # on valide que c’est bien un email
    created_at: Optional[str] = None  # optionnel à la création

class OrganismeUpdate(BaseModel):
    nom: Optional[str] = None
    adresse: Optional[str] = None
    ville: Optional[str] = None
    code_postal: Optional[str] = None
    contact: Optional[EmailStr] = None

    class Config:
        # pour que FastAPI accepte les mises à jour partielles
        extra = "forbid"
