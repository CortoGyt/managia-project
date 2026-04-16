import re

from bson import ObjectId
from pydantic import BaseModel, Field, SecretStr, ConfigDict, model_validator, field_validator
from typing import Optional, List

from app.core.utils import load_roles, get_default_role, ROLES_FILEPATH
from app.core.validators import validate_password
from app.core.constants import EMAIL_REGEX

# Charger les rôles et le rôle par défaut depuis le fichier JSON
ROLES = load_roles(ROLES_FILEPATH)
DEFAULT_ROLE = get_default_role(ROLES_FILEPATH)


# Modèle de base pour l'utilisateur
class UserBase(BaseModel):
    """
    Classe de base pour les modèles d'utilisateur. Contient les champs communs à tous les modèles d'utilisateur.
    """
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
    
    email: str
    hashed_password: str
    is_active: bool = True
    is_configured: bool = False
    roles: List[str] = Field(default_factory=lambda: [DEFAULT_ROLE])
    organism_id: Optional[str] = Field(default=None, alias="organism")
    group_id: Optional[str] = None  # Group is a subdivision of organism, used for Formateur access control

    @field_validator('email')
    def validate_email_field(cls, value):
        """
        Valide que l'adresse email est dans un format correct.

        Args:
            value (str): L'adresse email à valider.

        Raises:
            ValueError: Si l'adresse email n'est pas valide.

        Returns:
            str: L'adresse email validée (minuscule).
        """
        if not re.match(EMAIL_REGEX, value.lower()):
            raise ValueError(f"{value} n'est pas une adresse email valide")
        return value.lower()

    @field_validator('roles')
    def validate_role(cls, value):
        """
        Valide que le rôle est un rôle valide.

        Args:
            value (str): Le rôle à valider.

        Raises:
            ValueError: Si le rôle n'est pas valide.

        Returns:
            str: Le rôle validé.

        """
        if isinstance(value, list):
            for role in value:
                if role not in ROLES:
                    raise ValueError(f"{role} n'est pas un rôle valide")
        else:
            if value not in ROLES:
                raise ValueError(f"{value} n'est pas un rôle valide")
        return value


# Modèle pour la création d'un utilisateur, inclut le mot de passe
class UserCreate(UserBase):
    """
    Modèle pour la création d'un utilisateur. Inclut un champ optionnel pour le mot de passe.
    ✓ NOTE: Le password est optionnel. Lorsqu'il n'est pas fourni, l'utilisateur est créé avec le statut "PENDING".
    Cela signifie que l'utilisateur doit définir son mot de passe via le lien de réinitialisation envoyé par email.
    Le hashing se fera dans le CRUD pour éviter les erreurs de validation.
    ✓ hashed_password défaut à 'PENDING' pour tous les nouveaux utilisateurs
    ✓ organisation_id est optionnel - sera validé au niveau du endpoint
    """
    hashed_password: str = "PENDING"  # Default to PENDING - will be set for all new users
    password: Optional[str] = None

    @field_validator('password')
    def validate_password_field(cls, value: str) -> str:
        """
        Valide que le mot de passe respecte les critères de sécurité.

        Args:
            value (str): Le mot de passe à valider.

        Raises:
            ValueError: Si le mot de passe ne respecte pas les critères.

        Returns:
            str: Le mot de passe validé (non haché, le hashing se fera dans le CRUD).
        """
        if value is None:
            return value
        is_valid, error_message = validate_password(value)
        if not is_valid:
            raise ValueError(error_message)
        return value


# Modèle pour l'affichage d'un utilisateur, inclut l'ID
class UserDisplay(UserBase):
    """
    Modèle pour l'affichage des informations d'un utilisateur. Inclut l'ID de l'utilisateur.
    """
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        json_schema_extra={
            "example": {
                "email": "johndoe@example.com",
                "is_active": False,
                "id": "507f1f77bcf86cd799439011",
                "roles": ["SuperAdmin"]
            }
        }
    )
    
    # exclude=True = hashed_password never serialized in API responses
    hashed_password: str = Field(default="", exclude=True)

    id: Optional[str] = Field(default=None, alias="_id")

    # Utiliser un validateur pour convertir l'ObjectId en str si nécessaire
    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """
        Convertit un ObjectId MongoDB en string pour l'affichage.

        Args:
            value (ObjectId | str): L'ID de l'utilisateur à valider.

        Returns:
            str: L'ID de l'utilisateur sous forme de chaîne de caractères.
        """
        if value is None:
            return None
        if isinstance(value, ObjectId):
            return str(value)
        return value


class UserInDB(UserBase):
    """
    Modèle pour les utilisateurs stockés dans la base de données. Inclut le mot de passe haché.
    """
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        json_schema_extra={
            "example": {
                "email": " email@mail.fr",
                "is_active": False,
                "id": "507f1f77bcf86cd799439011",
                "roles": ["SuperAdmin"],
                "hashed_password": "hashed_password_here",
                "organisme_id" : "Isen Ouest"
            },
            "title": "UserInDB"
        }
    )
    
    hashed_password: SecretStr


# Modèle pour les opérations de mise à jour
class UserUpdate(BaseModel):
    """
    Modèle pour la mise à jour des informations d'un utilisateur. Permet de modifier le nom d'utilisateur, l'email et l'état actif.
    """
    model_config = ConfigDict(arbitrary_types_allowed=False)
    
    email: Optional[str] = None
    is_active: Optional[bool] = None
    roles: Optional[list] = None
    group_id: Optional[str] = None


# Modèle pour le changement de mot de passe
class PasswordChange(BaseModel):
    old_password: str
    new_password: str
    confirm_new_password: str

    @field_validator('new_password')
    def validate_new_password(cls, value, info):
        if value != info.data.get('confirm_new_password'):
            raise ValueError('Passwords do not match')
        return value


