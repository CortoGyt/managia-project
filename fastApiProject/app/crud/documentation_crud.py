from typing import List

from app.crud.base_crud import BaseCRUD
from app.models.documentation_model import DocDisplay


class DocumentationCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.documentation_collection

    def get_all_docs(self) -> List[DocDisplay]:
        result = []
        for doc in self.db.find():
            result.append(DocDisplay(**doc))
        return result

    def get_doc_by_categorie(self, categorie: str) -> List[DocDisplay]:
        result = []
        for doc in self.db.find({"categorie": categorie}):
            result.append(DocDisplay(**doc))
        return result
