from datetime import datetime, timezone

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SessionBase(BaseModel):
    """
    REFACTORED Session model refactoré

    CHANGEMENTS (from previous version):
    - SUPPRIMÉ: participants (List[str]) : dérivé de group_id à la place
    - SUPPRIMÉ: emails (List[str]) : dérivé de group_id à la place
    - RÉINTRODUIT: formateur_id (str) : référence à user._id (requis à la création)
    - MIS À JOUR: formateur_name maintenant Optionnel, dérivé côté serveur à partir de l'utilisateur formateur_id
    - AJOUTÉ: group_id (requis) : lien unique vers le groupe avec tous les membres
    - AJOUTÉ: status ("En cours" / "Terminé") : suivre le cycle de vie de la session
    - MIS À JOUR: end_time maintenant REQUIS (défini par l'utilisateur, non dérivé automatiquement), le serveur valide end_time > start_time
    - AJOUTÉ: source_template_id (optionnel) : référence à SessionTemplate si cloné (immuable)

    MongoDB collection: session_db

    CHAMPS IMMUTABLES (après création) :
    - session_name
    - group_id
    - formateur_id
    - formateur_name (figé à la création)
    - organization_id
    - start_time
    - end_time (figé à la création)
    - model_allocation (figé à la création)
    - source_template_id (figé à la création)
    """
    model_config = ConfigDict(protected_namespaces=())

    session_name: str = Field(..., min_length=1, description="Nom de la session")
    description: str | None = Field(None, description="Description optionnelle de la session")
    start_time: datetime = Field(..., description="Horodatage de début de la session")
    end_time: datetime = Field(..., description="Horodatage de fin de la session (doit être > start_time)")
    formateur_id: str = Field(..., description="Référence à user._id (rôle Formateur requis)")
    formateur_name: str | None = Field(None, description="Nom affiché du formateur mis en cache (dérivé côté serveur à partir de formateur_id)")
    organization_id: str = Field(..., description="ID de l'organisation")
    group_id: str = Field(..., description="ID du groupe lié à group_db.membres")
    model_allocation: list[str] = Field(
        default_factory=list,
        description="IDs des modèles d'IA alloués à cette session (cumulatif pour les sessions qui se chevauchent)"
    )
    source_template_id: str | None = Field(
        None,
        description="Référence à SessionTemplate._id si cloné à partir d'un modèle (immuable)"
    )
    status: str = Field(
        default="En cours",
        pattern="^(En cours|Terminé)$",
        description="Statut de la session : 'En cours' ou 'Terminé'"
    )

    @field_validator('group_id')
    def validate_group_id(cls, value):
        """group_id must be non-empty string"""
        if not value or not isinstance(value, str):
            raise ValueError("group_id doit être une chaîne non vide")
        return value

    @field_validator('status')
    def validate_status(cls, value):
        """Le statut doit être soit 'En cours' soit 'Terminé'"""
        if value not in ["En cours", "Terminé"]:
            raise ValueError("Le statut doit être 'En cours' ou 'Terminé'")
        return value

    @field_validator('start_time', 'end_time')
    def ensure_utc_tzinfo(cls, value):
        """
        Attache le tzinfo UTC aux datetimes naïfs.

        MongoDB (pymongo, non tz_aware) renvoie des datetimes naïfs lors de la lecture, même
        si l'instant stocké est en UTC. Sans cela, Pydantic sérialise
        ces valeurs sans indicateur de fuseau horaire, et le nouveau Date(...) du frontend
        interprète alors la chaîne comme heure locale au lieu de UTC, ce qui entraîne un
        bug d'affichage confirmé (par ex. 11:30 saisi, 9:30 affiché).
        Les valeurs entrantes depuis JSON portent déjà un 'Z'/offset et sont analysées comme
        tz-aware, donc c'est une opération nulle lors de la création et ne concerne que la lecture.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @model_validator(mode='after')
    def validate_end_time_after_start_time(self):
        """end_time must be strictly after start_time"""
        if self.end_time and self.start_time and self.end_time <= self.start_time:
            raise ValueError(f"end_time ({self.end_time}) doit être strictement après start_time ({self.start_time})")
        return self


class SessionCreate(SessionBase):
    """Modèle pour la création d'une nouvelle session"""


class SessionDisplay(SessionBase):
    """Modèle pour les réponses API inclut _id, avec des champs hérités optionnels pour la compatibilité ascendante"""
    id: str = Field(default="", alias="_id")

    # Override les champs requis en Optional pour la compatibilité ascendante avec les documents hérités
    formateur_id: str | None = Field(None, description="Reference to user._id (Formateur role required)")
    end_time: datetime | None = Field(None, description="Session end timestamp (must be > start_time)")

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """Converti MongoDB ObjectId en chaîne"""
        if isinstance(value, ObjectId):
            return str(value)
        return value or ""


class SessionUpdate(BaseModel):
    """Modèle pour les mises à jour partielles de session - tous les champs sont optionnels"""
    model_config = ConfigDict(extra='forbid', arbitrary_types_allowed=True)

    description: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    status: str | None = Field(None, pattern="^(En cours|Terminé)$")

    # REMARQUE : Ces champs sont IMMUTABLES après la création (ne sont pas des champs de ce modèle)
    # - session_name
    # - group_id
    # - formateur_id
    # - formateur_name
    # - organization_id
    # - model_allocation
    # - source_template_id


class SessionInDB(SessionBase):
    """Modèle pour les sessions dans la base de données avec des horodatages"""
    id: str | None = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value
