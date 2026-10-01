from datetime import datetime

from app.models.admin_assignment_model import AdminAssignment
from app.models.infos_legales_model import InfosLegalesOrganisme
from pydantic import ConfigDict, EmailStr, Field


class Organisme(InfosLegalesOrganisme):
    model_config = ConfigDict(populate_by_name=True)

    id: str | None = Field(default=None, alias="_id")
    nom: str
    adresse: str
    ville: str
    code_postal: str
    contact: EmailStr
    org_code: str = Field(
        ...,
        description="code unique pour la génération de matricule (e.g., ISEN, ESTACA)"
    )
    created_at: datetime | None = None
    admin_ids: list[str] | None = Field(default_factory=list, description="Liste des IDs des administrateurs liés à cet organisme")
    primary_admin_id: str | None = Field(default=None, description="ObjectId de l'administrateur principal pour cet organisme")


class OrganismeCreate(InfosLegalesOrganisme):
    """Création d'un organisme avec affectation optionnelle d'un administrateur."""
    model_config = ConfigDict(populate_by_name=True)

    nom: str
    adresse: str
    ville: str
    code_postal: str
    contact: EmailStr
    org_code: str = Field(
        ...,
        description="code unique pour la génération de matricule (e.g., ISEN, ESTACA)"
    )
    admin_assignment: AdminAssignment | None = Field(default=None, description="Configuration d'affectation d'administrateur optionnelle")


class OrganismeUpdate(InfosLegalesOrganisme):
    model_config = ConfigDict(extra="forbid")

    nom: str | None = None
    adresse: str | None = None
    ville: str | None = None
    code_postal: str | None = None
    contact: EmailStr | None = None
    org_code: str | None = None
    admin_ids: list[str] | None = None
    primary_admin_id: str | None = None
