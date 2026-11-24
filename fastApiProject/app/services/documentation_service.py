
from app.crud.documentation_crud import DocumentationCRUD
from app.models.documentation_model import DocDisplay
from app.services.base import ServiceBase


class DocumentationService(ServiceBase):
    def __init__(self):
        super().__init__()
        self.crud = DocumentationCRUD()

    def obtenir_tous_les_documents(self) -> list[DocDisplay]:
        return self.crud.obtenir_tous_les_documents()

    def obtenir_document_par_categorie(self, categorie: str) -> list[DocDisplay]:
        return self.crud.obtenir_document_par_categorie(categorie)
