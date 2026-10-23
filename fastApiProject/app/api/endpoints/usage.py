from app.api.dependencies import get_current_user
from app.core.logger import get_logger
from app.crud.usage_crud import UsageCRUD
from app.models.usage_model import UserGlobalUsage
from fastapi import APIRouter, Query, Security

logger = get_logger(__name__)

router = APIRouter()
usage_crud = UsageCRUD()

# Mois demandé pour la consommation : AAAA-MM
FORMAT_MOIS = r"^20\d{2}-(0[1-9]|1[0-2])$"

@router.get("/my-usage", response_model=UserGlobalUsage)
async def get_my_usage(current_user = Security(get_current_user)):
    """
    Renvoie le résumé global de consommation pour l'utilisateur actuellement authentifié.

    Agrège les données de consommation sur tous les types de médias (texte, génération
    d'images, génération de vidéos) et renvoie les indicateurs clés tels que le coût total
    et le volume de tokens.
    """
    return await usage_crud.get_all_user_usage(current_user.email)

@router.get("/my-current-month", response_model=UserGlobalUsage)
async def get_my_current_month_usage(current_user = Security(get_current_user)):
    """
    Renvoie le résumé de consommation du mois calendaire en cours pour l'utilisateur authentifié.

    Filtre les données de consommation pour n'inclure que les enregistrements créés
    dans le mois calendaire en cours (du 1er au 1er), agrégés sur tous les types de médias.
    """
    return await usage_crud.get_current_month_usage(current_user.email)

@router.get("/hierarchy", response_model=dict)
async def get_usage_by_hierarchy(
    mois: str | None = Query(None, pattern=FORMAT_MOIS),
    current_user = Security(get_current_user)
):
    """
    Renvoie les données de consommation selon la hiérarchie des rôles de l'utilisateur courant.

    - SuperAdmin : voit la consommation de TOUS les utilisateurs
    - Admin : voit la consommation de tous les utilisateurs de son organisme
    - Formateur : voit la consommation de tous les utilisateurs de son groupe
    - Formé : ne voit que sa propre consommation
    """
    return await usage_crud.get_usage_by_role_hierarchy(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=None,  # Phase 1 : les utilisateurs appartiennent désormais aux groupes via group.membres[], pas un champ direct
        mois=mois
    )

@router.get("/hierarchy-options", response_model=dict)
async def get_hierarchy_filtering_options(current_user = Security(get_current_user)):
    """
    Renvoie les options de filtrage disponibles pour le tableau de bord de consommation.

    Selon le rôle :
    - SuperAdmin : tous les organismes, tous les groupes, tous les utilisateurs
    - Admin : son organisme, les groupes de son organisme, les utilisateurs de son organisme
    - Formateur : son groupe, les utilisateurs de son groupe
    - Formé : lui-même uniquement
    """
    logger.info(f"[OPTIONS DE CONSOMMATION] Récupération des options de hiérarchie pour l'utilisateur : {current_user.email}, rôles : {current_user.roles}")
    result = usage_crud.get_hierarchy_options(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=None  # Phase 1 : les utilisateurs appartiennent désormais aux groupes via group.membres[], pas un champ direct
    )
    logger.info(f"[OPTIONS DE CONSOMMATION] {len(result.get('available_filters', []))} option(s) de filtre trouvée(s)")
    return result

@router.get("/hierarchy-filtered", response_model=dict)
async def get_usage_by_filter(
    filter_type: str | None = None,
    filter_id: str | None = None,
    mois: str | None = Query(None, pattern=FORMAT_MOIS),
    current_user = Security(get_current_user)
):
    """
    Renvoie les données de consommation filtrées par une entité précise.

    Types de filtre :
    - organization : un organisme précis (SuperAdmin et Admin uniquement)
    - group : un groupe précis (SuperAdmin, Admin du même organisme, Formateur du groupe)
    - user : un utilisateur précis (SuperAdmin, Admin de l'organisme, Formateur du groupe, ou soi-même)

    Si aucun filtre n'est précisé, renvoie les données selon la hiérarchie des rôles de l'utilisateur.
    """
    logger.info(f"[CONSOMMATION FILTRÉE] Filtrage de la consommation pour {current_user.email}, filter_type={filter_type}, filter_id={filter_id}")
    result = usage_crud.get_usage_by_filter(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=None,  # Phase 1 : les utilisateurs appartiennent désormais aux groupes via group.membres[], pas un champ direct
        filter_type=filter_type,
        filter_id=filter_id,
        mois=mois
    )
    logger.info(f"[CONSOMMATION FILTRÉE] {len(result.get('details', []))} élément(s) de consommation trouvé(s)")
    return result
