from fastapi import APIRouter, Depends, HTTPException, Request, status
from typing import List
from pydantic import BaseModel, ConfigDict

from fastApiProject.app.services.preferences_service import preferences_service
from fastApiProject.app.api.dependencies import require_roles
from fastApiProject.app.models.users_model import UserDisplay
from fastApiProject.app.core.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


def _ensure_org_access(org_id: str, current_user: UserDisplay) -> None:
    if "SuperAdmin" in current_user.roles:
        return

    user_org_id = getattr(current_user, "organism_id", None)
    if user_org_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this organisation")


class PreferenceUpdate(BaseModel):
    """Request model for updating organism preferences."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "allowed_models": ["mistral-small", "gpt-4o-mini", "dall-e-3"]
            }
        }
    )
    allowed_models: List[str]


@router.get("/{org_id}/preferences", tags=["preferences"])
async def get_org_preferences(
    org_id: str,
    request: Request,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin", "Admin"))
):
    """
    Get organization's allowed models preference.

    Only SuperAdmin and Admin roles can access this endpoint.

    Args:
        org_id: Organization ID
        current_user: Authenticated user (must be Admin or SuperAdmin)

    Returns:
        dict: Organization ID and list of allowed models
    """
    try:
        _ensure_org_access(org_id, current_user)
        result = await preferences_service.get_org_preferences(org_id)
        logger.info(f"Retrieved preferences for org {org_id}")
        return result
    except Exception as e:
        logger.error(f"Error fetching preferences for org {org_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching preferences")


@router.put("/{org_id}/preferences", tags=["preferences"])
async def update_org_preferences(
    org_id: str,
    body: PreferenceUpdate,
    request: Request,
    current_user: UserDisplay = Depends(require_roles("SuperAdmin", "Admin"))
):
    """
    Update organization's allowed models preference.

    Only SuperAdmin and Admin roles can update preferences.

    Args:
        org_id: Organization ID
        body: PreferenceUpdate model with allowed_models list
        current_user: Authenticated user (must be Admin or SuperAdmin)

    Returns:
        dict: Updated organization preference

    Raises:
        HTTPException 400: If invalid models provided
        HTTPException 500: If update fails
    """
    try:
        _ensure_org_access(org_id, current_user)
        result = await preferences_service.update_org_preferences(org_id, body.allowed_models)
        logger.info(f"Preferences updated for org {org_id} by user {current_user.email}")
        return result

    except ValueError as e:
        # Invalid models error
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error updating preferences for org {org_id}: {e}")
        raise HTTPException(status_code=500, detail="Error updating preferences")
