from typing import Optional
from bson import ObjectId
from pymongo.collection import Collection


class BaseCRUD:
    """
    Generic MongoDB CRUD helpers.
    Subclasses set self.db to a pymongo Collection in their __init__.
    """

    db: Collection

    def _get_by_id(self, doc_id: str) -> Optional[dict]:
        """Return one document by _id, or None."""
        return self.db.find_one({"_id": ObjectId(doc_id)})

    def _list(self, query: dict = None, sort_field: str = None, sort_dir: int = -1) -> list:
        """Return all documents matching query (default: all)."""
        if query is None:
            query = {}
        cursor = self.db.find(query)
        if sort_field:
            cursor = cursor.sort(sort_field, sort_dir)
        return list(cursor)

    def _insert(self, document: dict) -> dict:
        """Insert a document and attach the generated _id to it."""
        result = self.db.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def _update(self, doc_id: str, fields: dict) -> Optional[dict]:
        """Apply $set patch to one document. Returns updated doc or None."""
        if fields:
            self.db.update_one({"_id": ObjectId(doc_id)}, {"$set": fields})
        return self._get_by_id(doc_id)

    def _delete(self, doc_id: str) -> bool:
        """Delete one document by _id. Returns True if deleted."""
        result = self.db.delete_one({"_id": ObjectId(doc_id)})
        return result.deleted_count > 0
