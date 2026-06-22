from typing import List
from fastApiProject.app.models.documentation_model import DocDisplay
from fastApiProject.app.services.base import ServiceBase
from fastApiProject.app.crud.documentation_crud import DocumentationCRUD

class DocumentationService(ServiceBase):
    def __init__(self):
        super().__init__()
        self.crud = DocumentationCRUD()

    def get_all_docs(self) -> List[DocDisplay]:
        return self.crud.get_all_docs()

    def get_doc_by_categorie(self, categorie: str) -> List[DocDisplay]:
        return self.crud.get_doc_by_categorie(categorie)
