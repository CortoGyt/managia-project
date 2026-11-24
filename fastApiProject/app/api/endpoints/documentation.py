from app.api.dependencies import get_current_user
from app.models.documentation_model import DocDisplay
from app.services.documentation_service import DocumentationService
from fastapi import APIRouter, Security

router = APIRouter()
documentation_service = DocumentationService()


@router.get("/all_docs/", response_model=list[DocDisplay], status_code=200)
async def read_all_docs(current_user=Security(get_current_user)):
    return documentation_service.obtenir_tous_les_documents()

@router.get("/docs/", response_model=list[DocDisplay], status_code=200)
async def read_docs_by_categorie(categorie: str, current_user=Security(get_current_user)):
    return documentation_service.obtenir_document_par_categorie(categorie)
