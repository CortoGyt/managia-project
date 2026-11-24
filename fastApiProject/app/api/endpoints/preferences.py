from app.api.dependencies import exiger_acces_organisme, exiger_roles
from app.core.audit import AuditAction, tracer_audit
from app.core.logger import get_logger
from app.models.users_model import UserDisplay
from app.services.preferences_service import preferences_service
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict

router = APIRouter()
logger = get_logger(__name__)


def _tracer(action, current_user, cible=None, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    """
    tracer_audit(logger, action, current_user.email, cible, org_id, details, erreur)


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
async def obtenir_preferences_organisme(
    org_id: str,
    request: Request,
    current_user: UserDisplay = Depends(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère la préférence de modèles autorisés de l'organisme.

    Tous les rôles peuvent accéder à cet endpoint.
    L'accès est contrôlé par exiger_acces_organisme() : SuperAdmin sans restriction, les autres rôles ne peuvent lire que leur propre organisme.

    Args:
        org_id: ID de l'organisme
        current_user: Utilisateur authentifié (SuperAdmin, Admin, Formateur ou Formé)

    Returns:
        dict: ID de l'organisme et liste des modèles autorisés
    """
    exiger_acces_organisme(org_id, current_user)
    result = await preferences_service.obtenir_preferences_organisme(org_id)
    logger.info(f"Préférences récupérées pour l'organisme {org_id}")
    return result


@router.put("/{org_id}/preferences", tags=["preferences"])
async def mettre_a_jour_preferences_organisme(
    org_id: str,
    body: PreferenceUpdate,
    request: Request,
    current_user: UserDisplay = Depends(exiger_roles("SuperAdmin", "Admin"))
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
    modeles = ",".join(body.allowed_models)
    try:
        exiger_acces_organisme(org_id, current_user)
        result = await preferences_service.mettre_a_jour_preferences_organisme(org_id, body.allowed_models)
    except ValueError as e:
        # Erreur de modèles invalides
        _tracer(AuditAction.MODEL_PREFERENCES_UPDATE, current_user, org_id, org_id, {"allowed_models": modeles}, erreur=e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        _tracer(AuditAction.MODEL_PREFERENCES_UPDATE, current_user, org_id, org_id, {"allowed_models": modeles}, erreur=e)
        raise
    _tracer(AuditAction.MODEL_PREFERENCES_UPDATE, current_user, org_id, org_id, {"allowed_models": modeles})
    return result
