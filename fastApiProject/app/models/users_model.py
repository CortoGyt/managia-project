from app.core.logger import get_logger
from bson import ObjectId
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

logger = get_logger(__name__)

from app.core.utils import ROLES_FILEPATH, charger_roles, obtenir_role_par_defaut
from app.core.validators import valider_mot_de_passe

ROLES = charger_roles(ROLES_FILEPATH)
DEFAULT_ROLE = obtenir_role_par_defaut(ROLES_FILEPATH)


class UserBase(BaseModel):
    """
    CLEAN UP User model

    CHANGEMENTS:
    - [ERREUR] SUPPRIMÉ : group_id les utilisateurs n'ont PLUS de référence directe au groupe

    RAISON : Les utilisateurs peuvent appartenir à plusieurs groupes (via group_db.membres[])
    Il s'agit de la base multi-groupes pour les fonctionnalités futures.

    MongoDB collection: users_db
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    email: EmailStr = Field(
        ...,
        description="Email de l'utilisateur (identifiant de connexion)",
    )
    hashed_password: str = Field(..., description="Mot de passe haché avec Bcrypt")
    is_active: bool = Field(True, description="Indique si le compte utilisateur est actif")
    is_configured: bool = Field(False, description="Indique si l'utilisateur a terminé la configuration")
    roles: list[str] = Field(
        default_factory=lambda: [DEFAULT_ROLE],
        description="Liste des rôles attribués"
    )
    organism_id: str | None = Field(
        default=None,
        alias="organism",
        description="Référence à l'ID de l'organisation"
    )
    prenom: str = Field(
        ...,
        description="Prénom de l'utilisateur (obligatoire)"
    )
    nom: str = Field(
        ...,
        description="Nom de l'utilisateur (obligatoire)"
    )
    matricule: str = Field(
        ...,
        description="Matricule unique de l'utilisateur (généré par le serveur, format : ORG_CODE-INITIALS-###)"
    )
    # [ERROR] group_id REMOVED   voir le commentaire plus haut

    @field_validator('organism_id', mode='before')
    def valider_id_organisme(cls, value):
        """Convertit l'ObjectId MongoDB en chaîne de caractères"""
        logger.debug(f"[validate_organism_id] Input: {value} (type: {type(value).__name__})")
        if value is None:
            return None
        if isinstance(value, ObjectId):
            result = str(value)
            logger.debug(f"  → Converti l'ObjectId en: {result}")
            return result
        return value

    @field_validator('roles')
    def valider_role(cls, value):
        """Valide que tous les rôles existent dans la configuration ROLES"""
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
    Model pour la création d'utilisateur.
    - le mot de passe est optionnel (par défaut "PENDING" pour les importations CSV)
    - le matricule est optionnel à l'entrée (None), sera généré par le serveur dans UserCRUD.creer_utilisateur()
    - L'utilisateur reçoit un lien de réinitialisation pour définir son propre mot de passe
    """
    hashed_password: str = "PENDING"
    password: str | None = None
    matricule: str | None = None  # Override pour rendre non requis à la construction ; généré uniquement par le serveur

    @field_validator('password')
    def valider_champ_mot_de_passe(cls, value: str) -> str:
        """Valide que le mot de passe respecte les exigences de sécurité"""
        if value is None:
            return value
        is_valid, error_message = valider_mot_de_passe(value)
        if not is_valid:
            raise ValueError(error_message)
        return value


class UserDisplay(UserBase):
    """
    Modèle pour les réponses API.
    - Inclut l'ID de l'utilisateur
    - Exclut hashed_password de la sérialisation
    - matricule est optionnel (gère les utilisateurs hérités sans champ matricule)
    - prenom et nom sont optionnels (gère les utilisateurs hérités sans champs de nom)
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
    id: str | None = Field(default=None, alias="_id")
    prenom: str | None = None
    nom: str | None = None
    matricule: str | None = None

    @field_validator('id', mode='before')
    def valider_id(cls, value):
        if value is None:
            return None
        if isinstance(value, ObjectId):
            return str(value)
        return value


class UserDisplayEnhanced(UserDisplay):
    """
    Modèle de réponse utilisateur enrichi avec les détails de l'organisation et du groupe.
    Utilisé pour les pages de gestion des utilisateurs où un contexte supplémentaire est nécessaire.

    Étend UserDisplay avec :
    - organism_name : Nom de l'organisation lisible par l'homme
    - group_names : Liste des noms de groupes lisibles par l'homme (l'utilisateur peut appartenir à plusieurs groupes)
    - group_ids : Mêmes groupes, par ID (appartenance directe, `group_db.membres`)
    - can_manage : Vrai si l'utilisateur courant (celui qui a fait la requête) peut gérer cet
      utilisateur (modifier, désactiver, supprimer, réinitialiser son mot de passe) selon la
      même règle que `UserService._verifier_permission_gestion`. Rempli par
      `obtenir_utilisateurs_accessibles_enrichis` ; vaut toujours `True` ailleurs (ex. `/users/me`, où la
      question ne se pose pas).
    """
    organism_name: str | None = Field(
        default=None,
        description="Nom de l'organisation (à partir de la collection organismes)"
    )
    group_names: list[str] = Field(
        default_factory=list,
        description="Liste des noms de groupes auxquels l'utilisateur appartient (à partir de la collection group_db)"
    )
    group_ids: list[str] = Field(
        default_factory=list,
        description="Liste des ID de groupes dont l'utilisateur est membre direct (group_db.membres)"
    )
    can_manage: bool = Field(
        default=True,
        description="Vrai si l'utilisateur courant peut gérer (modifier/désactiver/supprimer/réinitialiser) cet utilisateur"
    )


class UserInDB(UserBase):
    """Modèle pour les utilisateurs tels que stockés dans la base de données"""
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
    """Modèle pour les mises à jour partielles des utilisateurs"""
    model_config = ConfigDict(extra='forbid', arbitrary_types_allowed=False)

    email: str | None = None
    is_active: bool | None = None
    roles: list[str] | None = None
    # NOTE: organism_id, matricule, et id sont immuables (ne sont pas des champs de ce modèle)
