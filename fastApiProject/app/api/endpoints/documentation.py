from app.api.dependencies import obtenir_utilisateur_courant
from app.models.documentation_model import DocDisplay
from app.services.documentation_service import DocumentationService
from fastapi import APIRouter, Security

router = APIRouter()
documentation_service = DocumentationService()


@router.get("/all_docs/", response_model=list[DocDisplay], status_code=200)
async def lire_toute_la_documentation(current_user=Security(obtenir_utilisateur_courant)):
    return documentation_service.obtenir_tous_les_documents()

@router.get("/docs/", response_model=list[DocDisplay], status_code=200)
async def lire_documents_par_categorie(categorie: str, current_user=Security(obtenir_utilisateur_courant)):
    return documentation_service.obtenir_document_par_categorie(categorie)
