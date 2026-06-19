from typing import List
from fastApiProject.app.models.documentation_model import DocDisplay
from fastApiProject.app.crud.documentation_crud import DocCRUD

class DocumentationService:
    def __init__(self):
        self.crud = DocCRUD()

    def get_all_docs(self) -> List[DocDisplay]:
        return self.crud.get_all_docs()

    def get_doc_by_categorie(self, categorie: str) -> List[DocDisplay]:
        return self.crud.get_doc_by_categorie(categorie)
