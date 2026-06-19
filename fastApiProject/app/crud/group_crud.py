from typing import List
from datetime import datetime

from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.crud.base_crud import BaseCRUD


class GroupCRUD(BaseCRUD):
    def __init__(self):
        self.db = MongoAccess().group_collection

    def add_group(self, organism_id: str, name: str) -> dict:
        group = {
            "organism_id": organism_id,
            "name": name,
            "created_at": datetime.now().isoformat(),
        }
        result = self.db.insert_one(group)
        group["_id"] = str(result.inserted_id)
        return group

    def list_groups(self, organism_id: str) -> List[dict]:
        return self._serialize_list(list(self.db.find({"organism_id": organism_id})))

    def delete_group(self, organism_id: str, name: str) -> bool:
        result = self.db.delete_one({"organism_id": organism_id, "name": name})
        return result.deleted_count > 0
