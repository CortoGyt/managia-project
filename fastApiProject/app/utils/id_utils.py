"""
utilitaire de conversion d'ID pour l'Option C : ObjectId dans la BD, chaînes dans l'API

Ce module fournit une conversion cohérente entre les ObjectIds de MongoDB et les chaînes
dans l'ensemble de l'application. Toutes les opérations de base de données utilisent ObjectId en interne,
mais la couche Python/FastAPI fonctionne exclusivement avec des chaînes.

Utilisation :
    from app.utils.id_utils import vers_object_id

    # Lors de la requête à MongoDB
    user_id_obj = vers_object_id(user_id_str)
    result = db.users.find_one({"_id": user_id_obj})
"""

from bson import ObjectId


def vers_object_id(value: str | ObjectId) -> ObjectId:
    """
    Convertit une chaîne ou un ObjectId en ObjectId.

    Args:
        value: Représentation sous forme de chaîne ou ObjectId

    Returns:
        ObjectId instance

    Raises:
        ValueError: Si la valeur n'est pas une chaîne ObjectId valide
    """
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    raise ValueError(f"Invalid ObjectId: {value}")
