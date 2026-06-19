"""
ServiceBase: Foundation for all MongoDB services.
Centralizes: MongoAccess initialization, ObjectId parsing, document serialization.
"""
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)


class ServiceBase:
    """Base class for all MongoDB services.

    Provides:
    - self.db, self.client from MongoAccess singleton
    - get_collection(name): explicit collection access (replaces __getattr__ typos)
    - _parse_id(raw_id, label): ObjectId parsing catching only InvalidId + TypeError
    - _parse_id_safe(raw_id): returns None instead of raising (batch operations)
    - _serialize_doc(doc, extra_id_fields): ObjectId → str conversion for API response
    - _serialize_docs(docs, extra_id_fields): batch version
    """

    def __init__(self):
        """Initialize with MongoAccess singleton."""
        self.mongo = MongoAccess()
        self.db = self.mongo.db
        self.client = self.mongo.client

    def get_collection(self, col_name: str):
        """Get collection by name. Explicit access, prevents __getattr__ typos.

        Args:
            col_name: Collection name (e.g., "users_db", "sessions_db")

        Returns:
            pymongo.collection.Collection
        """
        return self.db[col_name]

    def _parse_id(self, raw_id: str, label: str = "ID") -> ObjectId:
        """Convert str → ObjectId with proper error handling.

        Only catches InvalidId (malformed hex) and TypeError (not a string).
        All other exceptions bubble up for caller to handle.

        Args:
            raw_id: String representation of ObjectId (24-char hex)
            label: Field name for error messages (e.g., "user_id", "group_id")

        Returns:
            bson.ObjectId

        Raises:
            HTTPException: 400 if empty or malformed, 500 on unexpected type error
        """
        if not raw_id:
            raise HTTPException(
                status_code=400,
                detail=f"{label} cannot be empty"
            )
        try:
            return ObjectId(raw_id)
        except InvalidId:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {label} format (must be 24-char hex string)"
            )
        except TypeError as e:
            logger.exception(f"Type error parsing {label}: {e}")
            raise HTTPException(status_code=500, detail="Internal error")

    def _parse_id_safe(self, raw_id: str) -> ObjectId | None:
        """Parse ID but return None instead of raising. For batch operations.

        Use when processing arrays of IDs and one bad ID shouldn't fail the whole batch.

        Args:
            raw_id: String representation of ObjectId

        Returns:
            bson.ObjectId or None if parsing fails
        """
        try:
            return ObjectId(raw_id) if raw_id else None
        except (InvalidId, TypeError):
            return None

    def _serialize_doc(self, doc: dict, extra_id_fields: list = None) -> dict:
        """Convert ObjectIds to strings in a document. Handles _id + custom ID fields.

        Always converts:
        - _id
        - Standard foreign keys: organism_id, primary_admin_id, session_id
        - Any arrays containing IDs: admin_ids, membre_ids

        Can also convert custom ID fields via extra_id_fields param.

        Args:
            doc: MongoDB document (dict)
            extra_id_fields: Additional field names to convert (e.g., ["user_id", "group_id"])

        Returns:
            Modified document with ObjectIds as strings. Original dict is mutated.
        """
        if not doc:
            return doc

        # Always convert _id
        if "_id" in doc and isinstance(doc["_id"], ObjectId):
            doc["_id"] = str(doc["_id"])

        # Convert standard foreign key fields
        standard_id_fields = ["organism_id", "primary_admin_id", "session_id"]
        for field in standard_id_fields + (extra_id_fields or []):
            if field in doc and isinstance(doc[field], ObjectId):
                doc[field] = str(doc[field])

        # Convert arrays of IDs
        id_array_fields = ["admin_ids", "membre_ids"]
        for field in id_array_fields:
            if field in doc and isinstance(doc[field], list):
                doc[field] = [
                    str(item) if isinstance(item, ObjectId) else item
                    for item in doc[field]
                ]

        return doc

    def _serialize_docs(self, docs: list, extra_id_fields: list = None) -> list:
        """Batch version of _serialize_doc(). Convert ObjectIds to strings in list of docs.

        Args:
            docs: List of MongoDB documents (dicts)
            extra_id_fields: Additional field names to convert

        Returns:
            List of modified documents with ObjectIds as strings
        """
        return [self._serialize_doc(doc, extra_id_fields) for doc in docs]
