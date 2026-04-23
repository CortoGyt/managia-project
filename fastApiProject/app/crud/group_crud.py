from typing import List, Optional
from datetime import datetime
from pymongo.collection import Collection
from app.connector.connectorBDD import MongoAccess

class GroupCRUD:
    def __init__(self):
        self.db = MongoAccess().db
        self.group_col: Collection = self.db.group_db

    def add_group(self, organism_id: str, name: str) -> dict:
        group = {
            "organism_id": organism_id,
            "name": name,
            "created_at": datetime.now().isoformat(),
        }
        result = self.group_col.insert_one(group)
        group["_id"] = str(result.inserted_id)
        return group

    def list_groups(self, organism_id: str) -> List[dict]:
        groups = list(self.group_col.find({"organism_id": organism_id}))
        for g in groups:
            g["_id"] = str(g["_id"])
        return groups

    def delete_group(self, organism_id: str, name: str) -> bool:
        result = self.group_col.delete_one({"organism_id": organism_id, "name": name})
        return result.deleted_count > 0
