
from app.crud.documentation_crud import DocumentationCRUD
from app.models.documentation_model import DocDisplay
from app.services.base import ServiceBase


class DocumentationService(ServiceBase):
    def __init__(self):
        super().__init__()
        self.crud = DocumentationCRUD()

    def get_all_docs(self) -> list[DocDisplay]:
        return self.crud.get_all_docs()

    def get_doc_by_categorie(self, categorie: str) -> list[DocDisplay]:
        return self.crud.get_doc_by_categorie(categorie)
