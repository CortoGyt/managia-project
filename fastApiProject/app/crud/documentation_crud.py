from typing import List

from app.connector.connectorBDD import MongoAccess
from app.crud.base_crud import BaseCRUD
from app.models.documentation_model import DocDisplay


class DocCRUD(BaseCRUD):
    def __init__(self):
        self.db = MongoAccess().documentation_collection

    def get_all_docs(self) -> List[DocDisplay]:
        return [DocDisplay(**doc) for doc in self.db.find()]

    def get_doc_by_categorie(self, categorie: str) -> List[DocDisplay]:
        return [DocDisplay(**doc) for doc in self.db.find({"categorie": categorie})]
