from datetime import datetime, timezone
from typing import Literal

from app.core.validators import valider_mot_de_passe
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class AdminAssignmentLink(BaseModel):
    """Lie un administrateur existant à un organisme."""
    mode: Literal["link_existing"]
    admin_user_id: str = Field(..., description="ObjectId de l'administrateur existant")


class AdminAssignmentCreate(BaseModel):
    """Crée un nouvel administrateur pour l'organisme."""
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
    password: str | None = None
    prenom: str = Field(..., description="Prénom de l'administrateur (requis)")
    nom: str = Field(..., description="Nom de l'administrateur (requis)")

    def validate_password_strength(self):
        """Valide que le mot de passe respecte les exigences de sécurité."""
        if not self.password:
            return
        is_valid, error_message = valider_mot_de_passe(self.password)
        if not is_valid:
            raise ValueError(error_message)


class AdminAssignmentNone(BaseModel):
    """Aucune assignation d'administrateur."""
    mode: Literal["none"]


# Type union pour l'assignation d'administrateur
AdminAssignment = AdminAssignmentLink | AdminAssignmentCreate | AdminAssignmentNone


class AdminDisplay(BaseModel):
    """Affiche les informations d'un administrateur lié à un organisme."""
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    email: str
    prenom: str | None = None
    nom: str | None = None
    is_active: bool
    is_primary: bool | None = None
    created_at: datetime | None = None

    @field_validator('created_at')
    def ensure_utc_tzinfo(cls, value):
        """
        Attache le fuseau horaire UTC aux datetime naïfs, même correctif que pour GroupDisplay/
        SessionBase/SessionTemplateDisplay. Confirmé via users_crud.py qui écrit
        datetime.now(timezone.utc) de façon naïve.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
