"""
ID Conversion Utilities for Option C: ObjectId in DB, Strings in API

This module provides consistent conversion between MongoDB ObjectIds and strings
across the entire application. All database operations use ObjectId internally,
but the Python/FastAPI layer works exclusively with strings.

Usage:
    from app.utils.id_utils import to_object_id, ensure_string_id

    # When querying MongoDB
    user_id_obj = to_object_id(user_id_str)
    result = db.users.find_one({"_id": user_id_obj})

    # When returning data (automatic via models with alias="_id")
    user_doc["id"] = ensure_string_id(user_doc.get("_id"))
"""

from bson import ObjectId
from typing import Optional, Any, Union


def is_valid_object_id(value: Any) -> bool:
    """Check if a value is a valid ObjectId or string representation of one."""
    if isinstance(value, ObjectId):
        return True
    if isinstance(value, str):
        return ObjectId.is_valid(value)
    return False


def to_object_id(value: Union[str, ObjectId]) -> ObjectId:
    """
    Convert string or ObjectId to ObjectId.

    Args:
        value: String representation or ObjectId

    Returns:
        ObjectId instance

    Raises:
        ValueError: If value is not a valid ObjectId string
    """
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    raise ValueError(f"Invalid ObjectId: {value}")


def ensure_string_id(value: Union[str, ObjectId, None]) -> Optional[str]:
    """
    Convert ObjectId or string to string representation.

    Args:
        value: ObjectId, string, or None

    Returns:
        String representation of ObjectId, or the string itself, or None
    """
    if value is None:
        return None
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, str):
        return value
    return str(value)


def serialize_doc(doc: dict, id_fields: list[str] = None) -> dict:
    """
    Serialize a MongoDB document by converting ObjectIds to strings.

    Args:
        doc: MongoDB document (may contain ObjectId objects)
        id_fields: List of field names to convert (defaults to ["_id"])

    Returns:
        Document with ObjectIds converted to strings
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
