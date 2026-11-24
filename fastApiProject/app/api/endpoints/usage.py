from app.api.dependencies import obtenir_utilisateur_courant
from app.core.logger import get_logger
from app.crud.usage_crud import UsageCRUD
from app.models.usage_model import UserGlobalUsage
from fastapi import APIRouter, Query, Security

logger = get_logger(__name__)

router = APIRouter()
usage_crud = UsageCRUD()

# Mois demandé pour la consommation : AAAA-MM
FORMAT_MOIS = r"^20\d{2}-(0[1-9]|1[0-2])$"

@router.get("/my-current-month", response_model=UserGlobalUsage)
async def obtenir_mon_usage_du_mois_courant(current_user = Security(obtenir_utilisateur_courant)):
    """
    Renvoie le résumé de consommation du mois calendaire en cours pour l'utilisateur authentifié.

    Filtre les données de consommation pour n'inclure que les enregistrements créés
    dans le mois calendaire en cours (du 1er au 1er), agrégés sur tous les types de médias.
    """
    return await usage_crud.obtenir_usage_du_mois_courant(current_user.email)

@router.get("/hierarchy", response_model=dict)
async def obtenir_usage_par_hierarchie(
    filter_type: str | None = None,
    filter_id: str | None = None,
    mois: str | None = Query(None, pattern=FORMAT_MOIS),
    current_user = Security(obtenir_utilisateur_courant)
):
    """
    Renvoie les données de consommation selon la hiérarchie des rôles de l'utilisateur courant.

    - SuperAdmin : voit la consommation de TOUS les utilisateurs
    - Admin : voit la consommation de tous les utilisateurs de son organisme
    - Formateur : voit la consommation de tous les utilisateurs de son groupe
    - Formé : ne voit que sa propre consommation

    Avec filter_type et filter_id, la consommation est restreinte à une entité précise :
    - organization : un organisme précis (SuperAdmin et Admin uniquement)
    - group : un groupe précis (SuperAdmin, Admin du même organisme, Formateur du groupe)
    - user : un utilisateur précis (SuperAdmin, Admin de l'organisme, Formateur du groupe, ou soi-même)
    """
    return usage_crud.obtenir_usage_par_filtre(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        filter_type=filter_type,
        filter_id=filter_id,
        mois=mois
    )

@router.get("/hierarchy-options", response_model=dict)
async def obtenir_options_filtrage_hierarchie(current_user = Security(obtenir_utilisateur_courant)):
    """
    Renvoie les options de filtrage disponibles pour le tableau de bord de consommation.

    Selon le rôle :
    - SuperAdmin : tous les organismes, tous les groupes, tous les utilisateurs
    - Admin : son organisme, les groupes de son organisme, les utilisateurs de son organisme
    - Formateur : son groupe, les utilisateurs de son groupe
    - Formé : lui-même uniquement
    """
    logger.info(f"[OPTIONS DE CONSOMMATION] Récupération des options de hiérarchie pour l'utilisateur : {current_user.email}, rôles : {current_user.roles}")
    result = usage_crud.obtenir_options_hierarchie(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
    )
    logger.info(f"[OPTIONS DE CONSOMMATION] {len(result.get('available_filters', []))} option(s) de filtre trouvée(s)")
    return result
