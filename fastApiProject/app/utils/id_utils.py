"""
utilitaire de conversion d'ID pour l'Option C : ObjectId dans la BD, chaînes dans l'API

Ce module fournit une conversion cohérente entre les ObjectIds de MongoDB et les chaînes
dans l'ensemble de l'application. Toutes les opérations de base de données utilisent ObjectId en interne,
mais la couche Python/FastAPI fonctionne exclusivement avec des chaînes.

Utilisation :
    from app.utils.id_utils import to_object_id, ensure_string_id

    # Lors de la requête à MongoDB
    user_id_obj = to_object_id(user_id_str)
    result = db.users.find_one({"_id": user_id_obj})

    # Lors du retour des données (automatique via les modèles avec alias="_id")
    user_doc["id"] = ensure_string_id(user_doc.get("_id"))
"""

from typing import Any

from bson import ObjectId


def is_valid_object_id(value: Any) -> bool:
    """Vérifie si une valeur est un ObjectId valide ou une représentation sous forme de chaîne."""
    if isinstance(value, ObjectId):
        return True
    if isinstance(value, str):
        return ObjectId.is_valid(value)
    return False


def to_object_id(value: str | ObjectId) -> ObjectId:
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


def ensure_string_id(value: str | ObjectId | None) -> str | None:
    """
    Convertit un ObjectId ou une chaîne en représentation sous forme de chaîne.

    Args:
        value: ObjectId, chaîne ou None

    Returns:
        Représentation sous forme de chaîne de l'ObjectId, ou la chaîne elle-même, ou None
    """
    if value is None:
        return None
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, str):
        return value
    return str(value)


def serialize_doc(doc: dict, id_fields: list[str] | None = None) -> dict:
    """
    Sérialise un document MongoDB en convertissant les ObjectIds en chaînes.

    Args:
        doc: Document MongoDB (peut contenir des objets ObjectId)
        id_fields: Liste des noms de champs à convertir (par défaut ["_id"])

    Returns:
        Document avec les ObjectIds convertis en chaînes
    """
    if not doc:
        return doc

    if id_fields is None:
        id_fields = ["_id"]

    result = doc.copy()
    for field in id_fields:
        if field in result:
            result[field] = ensure_string_id(result[field])

    return result
