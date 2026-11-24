
from app.crud.base_crud import BaseCRUD
from app.models.documentation_model import DocDisplay


class DocumentationCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.documentation_collection

    def obtenir_tous_les_documents(self) -> list[DocDisplay]:
        result = []
        for doc in self.db.find():
            result.append(DocDisplay(**doc))
        return result

    def obtenir_document_par_categorie(self, categorie: str) -> list[DocDisplay]:
        result = []
        for doc in self.db.find({"categorie": categorie}):
            result.append(DocDisplay(**doc))
        return result
