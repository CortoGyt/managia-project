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
from app.services.models_config_service import ModelsConfigService
from app.core.logger import get_logger
from app.core.exceptions import AppException, ValidationException

logger = get_logger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])

models_config_service = ModelsConfigService()


@router.get("/models-config", response_model=List[dict])
async def get_models_config(
    current_user: UserDisplay = Depends(require_roles("SuperAdmin"))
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
        logger.info(f"Fetching models config for user: {current_user.email}")
        models = models_config_service.get_all_models()
        return models
    except AppException as e:
        logger.error(f"Error fetching models config: {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch models configuration"
        )
    except Exception as e:
        logger.error(f"Unexpected error in get_models_config: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.post("/models-config/toggle", response_model=dict)
async def toggle_model(
    payload: dict,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin"))
):
    """
    Toggle a model's active/inactive state and trigger sync.

    SuperAdmin only.

    Request body:
    {
        "model_id": "gpt-4o-mini",
        "is_active": true
    }

    Returns updated model config.
    """
    try:
        model_id = payload.get("model_id")
        is_active = payload.get("is_active")

        if not model_id or is_active is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: model_id, is_active"
            )

        logger.info(
            f"User {current_user.email} toggling model {model_id} to {is_active}"
        )

        result = models_config_service.toggle_model(model_id, is_active)
        logger.info(f"Model toggled successfully: {model_id}")
        return result

    except ValidationException as e:
        logger.warning(f"Validation error in toggle_model: {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.message
        )
    except AppException as e:
        logger.error(f"Error toggling model: {e.log_details}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.message or "Failed to update model configuration"
        )
    except Exception as e:
        logger.error(f"Unexpected error in toggle_model: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )
