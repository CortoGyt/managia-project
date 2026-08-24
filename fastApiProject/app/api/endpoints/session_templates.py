from fastapi import APIRouter, HTTPException, Security

from app.api.dependencies import get_current_user, require_roles
from app.models.session_template_model import (
    SessionTemplateCreate,
    SessionTemplateDisplay,
    SessionTemplateUpdate,
    CloneSessionTemplateRequest,
)
from app.models.session_model import SessionDisplay
from app.services.session_template_service import SessionTemplateService

router = APIRouter()
template_service = SessionTemplateService()


@router.post("/create", response_model=SessionTemplateDisplay, status_code=201)
async def create_template(
    template_data: SessionTemplateCreate,
    current_user=Security(require_roles("SuperAdmin", "Admin")),
):
    """
    Create a new session template.

    REQUIRED FIELDS in SessionTemplateCreate:
    - name: str (unique per organization)
    - template_type: "video_course" or "text_course"
    - default_duration: int (minutes, must be > 0)
    - organization_id: str (MongoDB org ID)

    OPTIONAL:
    - description: str
    - model_allocation: List[str] (AI model IDs)

    IMMUTABLE FIELDS (after creation):
    - name
    - template_type
    - organization_id

    ACCESS CONTROL:
    - SuperAdmin: can create templates in any org
    - Admin: can create templates only in their own org (organization_id forced)

    Returns:
        SessionTemplateDisplay with created template ID
    """
    return await template_service.create_template(template_data, current_user)


@router.get("/", response_model=list[SessionTemplateDisplay])
async def list_templates(
    org_id: str = None,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
):
    """
    List all session templates for organization.

    QUERY PARAMS:
    - org_id: Optional organization ID to filter by

    ACCESS CONTROL:
    - SuperAdmin: can list templates from any org (or all if no org_id)
    - Admin/Formateur: can only list templates from their own org (org_id param ignored)

    Returns:
        List of SessionTemplateDisplay objects
    """
    return template_service.get_all_templates(current_user, org_id)


@router.get("/{template_id}", response_model=SessionTemplateDisplay)
async def get_template(
    template_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
):
    """
    Get single session template by ID.

    ACCESS CONTROL:
    - SuperAdmin: can access any template
    - Admin/Formateur: can only access templates from their own org

    Args:
        template_id: MongoDB template ID

    Returns:
        SessionTemplateDisplay

    Raises:
        HTTPException 404: template not found
        HTTPException 403: not authorized to access this template
    """
    return template_service.get_template(template_id, current_user)


@router.put("/{template_id}", response_model=SessionTemplateDisplay)
async def update_template(
    template_id: str,
    template_data: SessionTemplateUpdate,
    current_user=Security(require_roles("SuperAdmin", "Admin")),
):
    """
    Update session template (partial update).

    IMMUTABLE FIELDS (cannot be updated):
    - name
    - template_type
    - organization_id

    UPDATABLE FIELDS:
    - description
    - model_allocation
    - default_duration

    ACCESS CONTROL:
    - SuperAdmin: can update any template
    - Admin: can update only templates from their own org

    Args:
        template_id: MongoDB template ID
        template_data: SessionTemplateUpdate

    Returns:
        Updated SessionTemplateDisplay

    Raises:
        HTTPException 404: template not found
        HTTPException 403: not authorized to update this template
    """
    return template_service.update_template(template_id, template_data, current_user)


@router.delete("/{template_id}")
async def delete_template(
    template_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin")),
):
    """
    Delete session template.

    ACCESS CONTROL:
    - SuperAdmin: can delete any template
    - Admin: can delete only templates from their own org

    Args:
        template_id: MongoDB template ID

    Returns:
        dict with deletion message

    Raises:
        HTTPException 404: template not found
        HTTPException 403: not authorized to delete this template
    """
    return template_service.delete_template(template_id, current_user)


@router.post("/{template_id}/clone", response_model=SessionDisplay, status_code=201)
async def clone_template_to_session(
    template_id: str,
    clone_request: CloneSessionTemplateRequest,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
):
    """
    Clone a SessionTemplate into a real Session instance.

    This creates a new Session with:
    - Instance-specific fields (group_id, formateur_id, start_time, end_time) from request
    - Template fields (model_allocation, template_type context) from template
    - source_template_id set for traceability

    REQUIRED FIELDS in CloneSessionTemplateRequest:
    - template_id: from URL path
    - group_id: str (MongoDB group ID)
    - formateur_id: str (MongoDB user ID, must have Formateur role)
    - start_time: datetime (ISO format)

    OPTIONAL FIELDS in CloneSessionTemplateRequest:
    - end_time: datetime; if None, derived as start_time + template.default_duration
    - session_name: str; if None, uses template.name
    - description: str; if None, uses template.description

    VALIDATION (delegated to create_session):
    - formateur_id must exist and have Formateur role
    - group_id must exist
    - end_time must be > start_time
    - session_name + formateur_id + group_id must be unique (prevents duplicates)

    ACCESS CONTROL:
    - User can only clone templates they can see (global or their org's private)
    - Cloned session created in user's organization

    Returns:
        SessionDisplay (newly created session with source_template_id)

    Raises:
        HTTPException 404: template not found or not visible to user
        HTTPException 403: not authorized to access this template
        HTTPException 400: invalid clone request (group/formateur invalid, etc.)
    """
    return template_service.clone_template_into_session(template_id, clone_request, current_user)
