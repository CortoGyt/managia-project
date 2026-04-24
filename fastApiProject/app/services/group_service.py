from typing import List
from app.crud.group_crud import GroupCRUD
from app.models.group_model import GroupCreate, GroupDisplay

class GroupService:
    def __init__(self):
        self.crud = GroupCRUD()

    def add_group(self, organism_id: str, name: str) -> dict:
        return self.crud.add_group(organism_id, name)

    def list_groups(self, organism_id: str) -> List[dict]:
        return self.crud.list_groups(organism_id)

    def delete_group(self, organism_id: str, name: str) -> bool:
        return self.crud.delete_group(organism_id, name)
