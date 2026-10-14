from app.api.dependencies import require_roles
from app.core.logger import get_logger
from app.models.reglages_model import ReglagesGlobauxUpdate, ReglagesOrganismeUpdate
from app.models.users_model import UserDisplay
from app.services.reglages_service import ReglagesService
from fastapi import APIRouter, Depends, HTTPException, status

router = APIRouter()
logger = get_logger(__name__)
service = ReglagesService()


def _verifier_acces_organisme(org_id: str, utilisateur: UserDisplay) -> None:
    if "SuperAdmin" in utilisateur.roles:
        return
    if getattr(utilisateur, "organism_id", None) != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès refusé pour cet organisme")


@router.get("")
async def lire_reglages_globaux(utilisateur: UserDisplay = Depends(require_roles("SuperAdmin"))):
    """Réglages globaux de consommation (taux USD vers EUR, marge, plafonds par défaut)."""
    return service.get_globaux()


@router.put("")
async def modifier_reglages_globaux(
    modification: ReglagesGlobauxUpdate,
    utilisateur: UserDisplay = Depends(require_roles("SuperAdmin")),
):
    """Modifie les réglages globaux. Seuls les champs envoyés changent."""
    return service.update_globaux(modification, utilisateur.email)


@router.get("/organismes/{org_id}")
async def lire_reglages_organisme(
    org_id: str,
    utilisateur: UserDisplay = Depends(require_roles("SuperAdmin", "Admin")),
):
    """Surcharges de l'organisme et valeurs réellement appliquées. Un Admin ne lit que son organisme."""
    _verifier_acces_organisme(org_id, utilisateur)
    return {
        "surcharges": service.get_surcharges(org_id),
        "effectifs": service.get_effectifs(org_id),
    }


@router.put("/organismes/{org_id}")
async def modifier_reglages_organisme(
    org_id: str,
    modification: ReglagesOrganismeUpdate,
    utilisateur: UserDisplay = Depends(require_roles("SuperAdmin")),
):
    """Modifie les surcharges d'un organisme (champ à null = retour à la valeur globale)."""
    service.update_surcharges(org_id, modification, utilisateur.email)
    return {
        "surcharges": service.get_surcharges(org_id),
        "effectifs": service.get_effectifs(org_id),
    }
