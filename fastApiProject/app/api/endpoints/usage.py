from fastapi import APIRouter, Security
from app.api.dependencies import get_current_user
from app.models.usage_model import UserGlobalUsage
from app.crud.usage_crud import UsageCRUD

router = APIRouter()
usage_crud = UsageCRUD()

@router.get("/my-usage", response_model=UserGlobalUsage)
async def get_my_usage(current_user = Security(get_current_user)):
    """
    Récupère le bilan de consommation globale de l'utilisateur connecté.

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

@router.get("/hierarchy", response_model=dict)
async def get_usage_by_hierarchy(current_user = Security(get_current_user)):
    """
    Récupère les données d'utilisation selon la hiérarchie des rôles.

    - SuperAdmin: Voit l'utilisation de TOUS les utilisateurs
    - Admin: Voit l'utilisation de tous les utilisateurs de son organisme
    - Formateur: Voit l'utilisation de tous les utilisateurs de son groupe
    - Formé: Voit uniquement sa propre utilisation

    Args:
        current_user (User): L'utilisateur authentifié injecté par le système de sécurité.

    Returns:
        dict: Les données d'utilisation avec total_cost, total_requests, details, et access_level.
    """
    return await usage_crud.get_usage_by_role_hierarchy(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=current_user.group_id
    )