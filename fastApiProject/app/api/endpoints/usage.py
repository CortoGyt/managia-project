from fastapi import APIRouter, Security
from app.api.dependencies import get_current_user
from app.models.usage_model import UserGlobalUsage
from app.crud.usage_crud import UsageCRUD

router = APIRouter()
usage_crud = UsageCRUD()

@router.get("/my-usage", response_model=UserGlobalUsage)
async def get_my_usage(current_user = Security(get_current_user)):
    """
    Récupère le bilan de consommation global de l'utilisateur connecté.

    Cette route interroge le service CRUD pour compiler les données d'utilisation 
    à travers tous les types de médias (LLM, Génération d'images, Vidéos). Elle 
    permet d'afficher des indicateurs clés comme le coût total et le volume de tokens.

    

    Args:
        current_user (User): L'utilisateur authentifié injecté par le système de sécurité.

    Raises:
        HTTPException: En cas de problème de récupération des données dans les différentes collections.

    Returns:
        UserGlobalUsage: Un objet structuré contenant le récapitulatif financier et technique de l'usage.
    """
    return await usage_crud.get_all_user_usage(current_user.email)