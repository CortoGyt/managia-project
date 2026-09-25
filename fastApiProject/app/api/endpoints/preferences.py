
from app.api.dependencies import require_roles
from app.core.logger import get_logger
from app.models.users_model import UserDisplay
from app.services.preferences_service import preferences_service
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict

router = APIRouter()
logger = get_logger(__name__)


def _ensure_org_access(org_id: str, current_user: UserDisplay) -> None:
    if "SuperAdmin" in current_user.roles:
        return

    user_org_id = getattr(current_user, "organism_id", None)
    if user_org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès refusé pour cet organisme")


class PreferenceUpdate(BaseModel):
    """Modèle de requête pour la mise à jour des préférences d'un organisme."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "allowed_models": ["mistral-small", "gpt-4o-mini", "dall-e-3"]
            }
        }
    )
    allowed_models: list[str]


@router.get("/{org_id}/preferences", tags=["preferences"])
async def get_org_preferences(
    org_id: str,
    request: Request,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Récupère la préférence de modèles autorisés de l'organisme.

    Les rôles SuperAdmin, Admin et Formateur peuvent accéder à cet endpoint.
    L'accès est contrôlé par _ensure_org_access() : SuperAdmin sans restriction, Admin/Formateur ne peuvent lire que leur propre organisme.

    Args:
        org_id: ID de l'organisme
        current_user: Utilisateur authentifié (doit être Admin, SuperAdmin ou Formateur)

    Returns:
        dict: ID de l'organisme et liste des modèles autorisés
    """
    _ensure_org_access(org_id, current_user)
    result = await preferences_service.get_org_preferences(org_id)
    logger.info(f"Préférences récupérées pour l'organisme {org_id}")
    return result


@router.put("/{org_id}/preferences", tags=["preferences"])
async def update_org_preferences(
    org_id: str,
    body: PreferenceUpdate,
    request: Request,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin", "Admin"))
):
    """
    Met à jour la préférence de modèles autorisés de l'organisme.

    Seuls les rôles SuperAdmin et Admin peuvent mettre à jour les préférences.

    Args:
        org_id: ID de l'organisme
        body: Modèle PreferenceUpdate avec la liste allowed_models
        current_user: Utilisateur authentifié (doit être Admin ou SuperAdmin)

    Returns:
        dict: Préférence de l'organisme mise à jour

    Raises:
        HTTPException 400: Si des modèles invalides sont fournis
        HTTPException 500: Si la mise à jour échoue
    """
    try:
        _ensure_org_access(org_id, current_user)
        result = await preferences_service.update_org_preferences(org_id, body.allowed_models)
        logger.info(f"Préférences mises à jour pour l'organisme {org_id} par l'utilisateur {current_user.email}")
        return result

    except ValueError as e:
        # Erreur de modèles invalides
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
