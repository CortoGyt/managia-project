from typing import List

from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.models.session_model import SessionBase, SessionUpdate
from fastApiProject.app.crud.base_crud import BaseCRUD


class SessionCRUD(BaseCRUD):
    def __init__(self):
        self.db = MongoAccess().sessions_collection

    def create_session(self, session_data: SessionBase) -> dict:
        doc = session_data.model_dump(by_alias=False)
        return self._insert(doc)

    def get_all_sessions(self, query: dict = None) -> List[dict]:
        return self._list(query or {}, sort_field="start_time", sort_dir=-1)

    def get_session(self, session_id: str) -> dict:
        return self._get_by_id(session_id)

    def delete_session(self, session_id: str) -> bool:
        return self._delete(session_id)

    def update_session(self, session_id: str, session_data: SessionUpdate) -> dict:
        fields = {}
        for key, value in session_data.model_dump().items():
            if value is not None:
                fields[key] = value
        return self._update(session_id, fields)
