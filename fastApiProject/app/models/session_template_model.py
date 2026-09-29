from datetime import datetime, timezone
from enum import Enum

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TemplateType(str, Enum):
    """types de template de session"""
    VIDEO_COURSE = "video_course"
    TEXT_COURSE = "text_course"
    IMAGE_COURSE = "image_course"


class SessionTemplateBase(BaseModel):
    """
    Modèle SessionTemplate plan de session réutilisable

    DESIGN:
    - entité autonome, PAS une variante de Session
    - Stocke uniquement les parties réutilisables, non spécifiques à l'instance : type, model_allocation, default_duration, org
    - PAS de champs spécifiques à l'instance : group_id, formateur_id, start_time, end_time
    - Les modèles deviennent des sessions plus tard via une action "clone" séparée (phase future)

    CHAMPS IMMUABLES (après la création):
    - template_type
    - name
    - organization_id

    MongoDB collection: session_templates_db
    """
    model_config = ConfigDict(protected_namespaces=())

    name: str = Field(..., min_length=1, max_length=255, description="Nom du template (unique par organisation)")
    description: str | None = Field(None, max_length=1000, description="Description optionnelle du modèle")
    template_type: TemplateType = Field(..., description="Type de template : video_course ou text_course")
    model_allocation: list[str] = Field(
        default_factory=list,
        description="IDs des modèles d'IA alloués aux sessions créées à partir de ce template"
    )
    default_duration: int = Field(
        ...,
        gt=0,
        description="Durée par défaut de la session en minutes (doit être > 0)"
    )
    organization_id: str | None = Field(
        None,
        description="ID de l'organisation : null=template global (toutes les organisations), string=privé à l'organisation"
    )


class SessionTemplateCreate(SessionTemplateBase):
    """Modèle pour la création d'un nouveau modèle"""


class SessionTemplateDisplay(SessionTemplateBase):
    """Modèle pour les réponses API - inclut _id et des horodatages"""
    id: str = Field(default="", alias="_id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """Converti MongoDB ObjectId en chaîne"""
        if isinstance(value, ObjectId):
            return str(value)
        return value or ""

    @field_validator('created_at', 'updated_at')
    def ensure_utc_tzinfo(cls, value):
        """
        Attache le tzinfo UTC aux datetimes naïfs   même correctif que GroupDisplay/SessionBase.
        Couvre le cas de la réponse de création où le dict en mémoire (construit avec
        datetime.now(timezone.utc)) est renvoyé directement sans un passage par Mongo,
        ce que tz_aware=True côté client seul ne corrige pas.
        """
        if value and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class SessionTemplateUpdate(BaseModel):
    """Modèle pour les mises à jour partielles de template - tous les champs optionnels sauf les immuables"""
    model_config = ConfigDict(extra='forbid', arbitrary_types_allowed=True, protected_namespaces=())

    description: str | None = Field(None, max_length=1000)
    model_allocation: list[str] | None = None
    default_duration: int | None = Field(None, gt=0)

    # REMARQUE : Ces champs sont IMMUTABLES après la création et seront rejetés s'ils sont envoyés :
    # - name
    # - template_type
    # - organization_id


class SessionTemplateInDB(SessionTemplateBase):
    """Modèle pour les templates dans la base de données avec des horodatages"""
    id: str | None = Field(None, alias="_id")
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        if isinstance(value, ObjectId):
            return str(value)
        return value


class CloneSessionTemplateRequest(BaseModel):
    """
    Payload de requête pour cloner un SessionTemplate en une Session.

    CONCEPTION :
    - template_id : depuis le chemin URL
    - group_id : groupe spécifique à l'instance
    - formateur_id : formateur spécifique à l'instance (doit avoir le rôle Formateur)
    - start_time : horodatage de début spécifique à l'instance
    - end_time : horodatage de fin spécifique à l'instance (optionnel) ; si None, dérivé de start_time + template.default_duration
    - session_name : nom de la session clonée (optionnel) ; si None, utilise le nom du template
    - description : remplacement facultatif de la description du template ou laisser None

    VALIDATION :
    - Tous les champs sont obligatoires sauf end_time, session_name, description
    - start_time doit être un datetime valide
    - Si end_time est fourni, il doit être > start_time (validé dans la couche service)
    - group_id et formateur_id validés par le service create_session
    """
    group_id: str = Field(..., min_length=1, description="ID du groupe pour la session clonée")
    formateur_id: str = Field(..., min_length=1, description="ID du formateur (doit avoir le rôle Formateur)")
    start_time: datetime = Field(..., description="Horodatage de début de la session")
    end_time: datetime | None = Field(
        None,
        description="Horodatage de fin de la session (doit être > start_time) ; si None, dérivé de start_time + template.default_duration"
    )
    session_name: str | None = Field(
        None,
        min_length=1,
        max_length=255,
        description="Nom de la session clonée ; si None, utilise le nom du template"
    )
    description: str | None = Field(
        None,
        max_length=1000,
        description="Remplacement facultatif de la description ; si None, utilise la description du template"
    )
