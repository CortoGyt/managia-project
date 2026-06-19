from fastapi import APIRouter, HTTPException, Security
from fastApiProject.app.api.dependencies import get_current_user
from fastApiProject.app.models.documentation_model import DocDisplay
from fastApiProject.app.services.documentation_service import DocumentationService


router = APIRouter()
documentation_service = DocumentationService()


@router.get("/all_docs/", response_model=list[DocDisplay], status_code=200)
async def read_all_docs(current_user=Security(get_current_user)):
    return documentation_service.get_all_docs()

@router.get("/docs/", response_model=list[DocDisplay], status_code=200)
async def read_docs_by_categorie(categorie: str, current_user=Security(get_current_user)):
    return documentation_service.get_doc_by_categorie(categorie)
