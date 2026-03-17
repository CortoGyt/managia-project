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

@router.get("/hierarchy-options", response_model=dict)
async def get_hierarchy_filtering_options(current_user = Security(get_current_user)):
    """
    Récupère les options de filtrage disponibles pour la page d'utilisation.
    
    Retourne les organisations, groupes et utilisateurs que l'utilisateur peut consulter
    en fonction de son rôle:
    
    - SuperAdmin: Toutes les organisations, tous les groupes, tous les utilisateurs
    - Admin: Leur organisation, les groupes de leur organisation, les utilisateurs de leur organisation
    - Formateur: Leur groupe, les utilisateurs de leur groupe
    - Formé: Seulement eux-mêmes

    Args:
        current_user (User): L'utilisateur authentifié.

    Returns:
        dict: Available filter options organized by type (organization, group, user).
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    try:
        logger.info(f"[USAGE OPTIONS] Fetching hierarchy options for user: {current_user.email}, roles: {current_user.roles}")
        result = usage_crud.get_hierarchy_options(
            current_user_email=current_user.email,
            current_user_roles=current_user.roles,
            current_user_organism_id=current_user.organism_id,
            current_user_group_id=current_user.group_id
        )
        logger.info(f"[USAGE OPTIONS] Found {len(result.get('available_filters', []))} filter options")
        return result
    except Exception as e:
        logger.error(f"[USAGE OPTIONS] Error fetching options: {str(e)}", exc_info=True)
        raise

@router.get("/hierarchy-filtered", response_model=dict)
async def get_usage_by_filter(
    filter_type: str = None,
    filter_id: str = None,
    current_user = Security(get_current_user)
):
    """
    Récupère les données d'utilisation filtrées par une entité spécifique.
    
    Permet de filtrer par:
    - organization: Une organisation spécifique (SuperAdmin et Admin seulement)
    - group: Un groupe spécifique (SuperAdmin, Admin du même org, et Formateur du groupe)
    - user: Un utilisateur spécifique (SuperAdmin, Admin de l'org, Formateur du groupe, ou self)
    
    Si no filter specified, retourne les données selon la hiérarchie des rôles par défaut.

    Args:
        filter_type (str): Type de filtre - "organization", "group", ou "user"
        filter_id (str): ID ou email de l'entité à filtrer
        current_user (User): L'utilisateur authentifié.

    Returns:
        dict: Usage data filtered by the specified entity with access_level and filtered_by info.
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    try:
        logger.info(f"[USAGE FILTERED] Filtering usage for {current_user.email}, filter_type={filter_type}, filter_id={filter_id}")
        result = usage_crud.get_usage_by_filter(
            current_user_email=current_user.email,
            current_user_roles=current_user.roles,
            current_user_organism_id=current_user.organism_id,
            current_user_group_id=current_user.group_id,
            filter_type=filter_type,
            filter_id=filter_id
        )
        logger.info(f"[USAGE FILTERED] Found {len(result.get('details', []))} usage items")
        return result
    except Exception as e:
        logger.error(f"[USAGE FILTERED] Error filtering usage: {str(e)}", exc_info=True)
        raise