"""
Admin-only endpoints for system configuration.

Includes:
- Models configuration (enable/disable)
- System settings management
"""

from typing import List
from fastapi import APIRouter, Depends, status, HTTPException

from app.api.dependencies import get_current_user, require_roles
from app.models.users_model import UserDisplay
from app.services.admin_service import AdminService
from app.core.logger import get_logger
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.core.exceptions import AppException, ValidationException

logger = get_logger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


def get_admin_service() -> AdminService:
    """Dependency injection for AdminService."""
    return AdminService()


@router.get("/models-config", response_model=List[dict])
async def get_models_config(
    current_user: UserDisplay = Depends(require_roles("SuperAdmin")),
    admin_service: AdminService = Depends(get_admin_service)
):
    """
    Get all models configuration (active and inactive).

    SuperAdmin only.

    Returns list of models with:
    - model_id: unique identifier
    - display_name: user-friendly name
    - description: model description
    - type: text|image|video
    - provider: model provider (openai, google, etc)
    - is_active: current state
    """
    try:
        models = admin_service.get_models_config()
        return models
    except AppException as e:
        logger.error(f"Error fetching models config: {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch models configuration"
        )



@router.post("/models-config/toggle", response_model=dict)
async def toggle_model(
    payload: dict,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin")),
    admin_service: AdminService = Depends(get_admin_service)
):
    """
    Toggle a model's active/inactive state and trigger sync.

    SuperAdmin only.

    Request body:
    {
        "model_id": "gpt-4o-mini",
        "is_active": true,
        "disabled_reason": "EdenAI no longer supports this model"  (required if is_active=false)
    }

    Returns updated model config with disable metadata.
    """
    model_id = payload.get("model_id")
    is_active = payload.get("is_active")
    disabled_reason = payload.get("disabled_reason")

    if not model_id or is_active is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required fields: model_id, is_active"
        )

    try:
        result = admin_service.toggle_model(
            model_id=model_id,
            is_active=is_active,
            user_email=current_user.email,
            disabled_reason=disabled_reason
        )

        # Audit log for model toggle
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

        logger.warning(f"Validation error in toggle_model: {e.log_details}")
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

        logger.error(f"Error toggling model: {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.message or "Failed to update model configuration"
        )
