from bson import ObjectId
from pydantic import BaseModel, field_validator, ConfigDict
from typing import Optional, Any


class CommentModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)
    
    user_email: Optional[str] = None
    titre: str
    rating: int
    contenu: str
    # Include MongoDB's _id for tracking in tests
    _id: Optional[Any] = None


class CommentModelDisplay(CommentModel):

    id: str

    @field_validator('id', mode='before')
    @classmethod
    def validate_id(cls, value):
        """
        Valide et transforme l'identifiant de la session.

        Si l'identifiant est une instance de ObjectId (identifiant unique de MongoDB),
        il le convertit en chaîne. Sinon, il retourne la valeur inchangée.

        Args:
            value : La valeur du champ id à valider.

        Returns:
            La valeur de l'identifiant validé et éventuellement transformé.
        """
        if isinstance(value, ObjectId):
            return str(value)
        return value

