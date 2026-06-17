from typing import Optional
from bson import ObjectId
from pymongo.collection import Collection


class BaseCRUD:
    def _serialize(self, doc: Optional[dict]) -> Optional[dict]:
        """Convert ObjectId fields to str in-place. Safe for None."""
        if doc is not None:
            for field in ("_id", "organism_id", "group_id", "primary_admin_id"):
                if field in doc and isinstance(doc[field], ObjectId):
                    doc[field] = str(doc[field])
            if "admin_ids" in doc and isinstance(doc["admin_ids"], list):
                doc["admin_ids"] = [
                    str(a) if isinstance(a, ObjectId) else a for a in doc["admin_ids"]
                ]
        return doc

    def _serialize_list(self, docs: list) -> list:
        """Serialize _id for every document in a list."""
        for doc in docs:
            self._serialize(doc)
        return docs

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
