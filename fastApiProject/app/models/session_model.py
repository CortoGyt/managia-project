from typing import List, Optional
from datetime import datetime, timedelta
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from bson import ObjectId
from email_validator import validate_email, EmailNotValidError


class SessionBase(BaseModel):
    """
    Modèle de base pour les informations de session.

    Attributs :
        session_name (str) : Nom de la session.
        description (Optional[str]) : Une description optionnelle de la session. Par défaut à None.
        start_time (datetime) : L'heure de début de la session.
        end_time (datetime) : L'heure de fin de la session.
        formateur_name (str) : Nom du formateur (pour affichage).
        formateur_id (Optional[str]) : ObjectId du formateur (lien vers users_db). Par défaut à None.
        participants (Optional[List[str]]) : Liste des ObjectIds des participants (lien vers users_db). Par défaut à None.
        emails (Optional[List[str]]) : Liste des emails des participants (pour affichage/rétrocompatibilité). Par défaut à None.
        organization_id (Optional[str]) : L'ID de l'organisme (organisation) associé à la session. Par défaut à None.
        group_id (Optional[str]) : L'ID du groupe associé à la session. Par défaut à None.
    """

    session_name: str
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime = None
    formateur_name: str
    formateur_id: Optional[str] = None
    participants: Optional[List[str]] = None
    emails: Optional[List[str]] = None
    organization_id: Optional[str] = None
    group_id: Optional[str] = None

    @field_validator('end_time', mode='before')
    def set_default_end_time(cls, v, info):
        return v or (info.data.get('start_time') + timedelta(hours=2) if info.data.get('start_time') else None)

    @field_validator('participants', mode='before')
    def validate_participant_id(cls, value):
        """
        Valide que l'identifiant du participant est un ObjectId valide (en tant que string).
        """
        if isinstance(value, list):
            for v in value:
                if not v or not isinstance(v, str):
                    raise ValueError(f"{v} doit être un string (ObjectId)")
        return value

    @field_validator('emails', mode='before')
    def validate_email(cls, value):
        """
        Valide que l'adresse email est dans un format correct.
        """
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if isinstance(value, list):
            for v in value:
                if not re.match(email_regex, v):
                    raise ValueError(f"{v} n'est pas une adresse email valide")
        return value


class SessionDisplay(SessionBase):
    """
    Modèle pour l'affichage des informations de session,
    étendant le modèle de base de session avec un identifiant.

    Attributs hérités de session_base et :
        id (str) : L'identifiant unique de la session,
        représenté sous forme de chaîne. Par défaut à une chaîne vide.

    Le champ 'id' est aliasé à '_id' pour s'aligner avec la structure de document de MongoDB.
    """
    id: str = Field(default="", alias="_id")

    @field_validator('id', mode='before')
    def validate_id(cls, value):
        """
        Valide et transforme l'identifiant de la session.

        Si l'identifiant est une instance de ObjectId (identifiant unique de MongoDB),
        il le convertit en chaîne. Sinon, il retourne la valeur inchangée.

        Paramètres :
            value : La valeur du champ id à valider.

        Retourne :
            La valeur de l'identifiant validé et éventuellement transformé.
        """
        if isinstance(value, ObjectId):
            return str(value)
        return value


class SessionUpdate(BaseModel):
    """
    Modèle pour la mise à jour des informations de session.

    Tous les champs sont optionnels, permettant des mises à jour partielles des données de la session.

    Attributs :
        description (Optional[str]) : La description de la session. Par défaut à None.
        start_time (Optional[datetime]) : L'heure de début de la session. Par défaut à None.
        end_time (Optional[datetime]) : L'heure de fin de la session. Par défaut à None.
        formateur_name (Optional[str]) : Nom du formateur (pour affichage). Par défaut à None.
        formateur_id (Optional[str]) : ObjectId du formateur. Par défaut à None.
        participants (Optional[List[str]]) : Liste des ObjectIds des participants. Par défaut à None.
        organization_id (Optional[str]) : L'ID de l'organisme associé à la session. Par défaut à None.
        group_id (Optional[str]) : L'ID du groupe associé à la session. Par défaut à None.

    La classe interne Config comprend des paramètres pour autoriser les types arbitraires
    et pour personnaliser les encodeurs JSON.
    Elle fournit également un exemple de charge utile dans 'schema_extra' pour illustrer
    un usage typique.
    """
    description: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    formateur_name: Optional[str] = None
    formateur_id: Optional[str] = None
    participants: Optional[List[str]] = None
    emails: Optional[List[str]] = None
    organization_id: Optional[str] = None
    group_id: Optional[str] = None

    @field_validator('participants', mode='before')
    def validate_participant_id(cls, value):
        """
        Valide que l'identifiant du participant est un ObjectId valide (en tant que string).
        """
        if isinstance(value, list):
            for v in value:
                if not v or not isinstance(v, str):
                    raise ValueError(f"{v} doit être un string (ObjectId)")
        return value

    @field_validator('emails', mode='before')
    def validate_email_in_update(cls, value):
        """
        Valide que l'adresse email est dans un format correct.
        """
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if isinstance(value, list):
            for v in value:
                if not re.match(email_regex, v):
                    raise ValueError(f"{v} n'est pas une adresse email valide")
        return value

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_schema_extra={
            "example": {
                "participants": ["507f1f77bcf86cd799439011", "507f1f77bcf86cd799439012"],
                "description": "A beginner's session on the basics of AI and machine learning.",
                "start_time": datetime.now(),
                "end_time": datetime.now() + timedelta(hours=24),
                "formateur_name": "John Doe",
                "formateur_id": "507f1f77bcf86cd799439010"
            }
        }
    )
