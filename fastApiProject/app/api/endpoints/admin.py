"""
Endpoints réservés aux administrateurs pour la configuration du système.

Comprend :
- Configuration des modèles (activer/désactiver)
- Gestion des paramètres système
"""


from app.api.dependencies import require_roles
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.core.exceptions import AppException, ValidationException
from app.core.logger import get_logger
from app.models.users_model import UserDisplay
from app.services.admin_service import AdminService
from fastapi import APIRouter, Depends, HTTPException, status

logger = get_logger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


def get_admin_service() -> AdminService:
    """Injection de dépendance pour AdminService."""
    return AdminService()


@router.get("/models-config", response_model=list[dict])
async def get_models_config(
    current_user: UserDisplay = Depends(require_roles("SuperAdmin")),
    admin_service: AdminService = Depends(get_admin_service)
):
    """
    Récupère la configuration de tous les modèles (actifs et inactifs).

    Réservé au SuperAdmin.

    Renvoie une liste de modèles avec :
    - model_id : identifiant unique
    - display_name : nom convivial
    - description : description du modèle
    - type : text|image|video
    - provider : fournisseur du modèle (openai, google, etc.)
    - is_active : état actuel
    """
    try:
        models = admin_service.get_models_config()
        return models
    except AppException as e:
        logger.error(f"Erreur lors de la récupération de la configuration des modèles : {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Échec de la récupération de la configuration des modèles"
        )



@router.post("/models-config/toggle", response_model=dict)
async def toggle_model(
    payload: dict,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin")),
    admin_service: AdminService = Depends(get_admin_service)
):
    """
    Bascule l'état actif/inactif d'un modèle et déclenche la synchronisation.

    Réservé au SuperAdmin.

    Corps de la requête :
    {
        "model_id": "gpt-4o-mini",
        "is_active": true,
        "disabled_reason": "EdenAI ne prend plus en charge ce modèle"  (requis si is_active=false)
    }

    Renvoie la configuration du modèle mise à jour, avec les métadonnées de désactivation.
    """
    model_id = payload.get("model_id")
    is_active = payload.get("is_active")
    disabled_reason = payload.get("disabled_reason")

    if not model_id or is_active is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Champs requis manquants : model_id, is_active"
        )

    try:
        result = admin_service.toggle_model(
            model_id=model_id,
            is_active=is_active,
            user_email=current_user.email,
            disabled_reason=disabled_reason
        )

        # Journal d'audit pour la bascule de modèle
        audit_msg = build_audit_log(
            action=AuditAction.ADMIN_MODEL_TOGGLE,
            actor_email=current_user.email,
            target=model_id,
            details={"new_state": "enabled" if is_active else "disabled", "reason": disabled_reason},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result

    except ValidationException as e:
        audit_msg = build_audit_log(
            action=AuditAction.ADMIN_MODEL_TOGGLE,
            actor_email=current_user.email,
            target=model_id,
            result=AuditResult.FAILURE,
            error_reason=str(e.message)
        )
        logger.warning(audit_msg)

        logger.warning(f"Erreur de validation dans toggle_model : {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message
        )
    except AppException as e:
        audit_msg = build_audit_log(
            action=AuditAction.ADMIN_MODEL_TOGGLE,
            actor_email=current_user.email,
            target=model_id,
            result=AuditResult.FAILURE,
            error_reason=str(e.message or e.log_details)
        )
        logger.warning(audit_msg)

        logger.error(f"Erreur lors de la bascule du modèle : {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.message or "Échec de la mise à jour de la configuration du modèle"
        )
