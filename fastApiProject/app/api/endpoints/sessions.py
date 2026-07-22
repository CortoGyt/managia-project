from datetime import datetime

from fastapi import APIRouter, HTTPException, Security, status
from bson import ObjectId

from app.api.dependencies import get_current_user, require_roles
from app.models.session_model import SessionCreate, SessionDisplay, SessionUpdate
from app.services.session_service import SessionService


router = APIRouter()
session_service = SessionService()


@router.post("/create_session", response_model=SessionDisplay, status_code=201)
async def create_session(
    session_data: SessionCreate,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Create a new session.

    REQUIRED FIELDS in SessionCreate:
    - session_name: str
    - start_time: datetime (ISO format)
    - end_time: datetime (ISO format, must be > start_time)
    - formateur_id: str (MongoDB user ID, user must have Formateur role)
    - group_id: str (MongoDB ID linking to group_db)
    - organization_id: str

    OPTIONAL:
    - description: str
    - status: "En cours" or "Terminé" (default "En cours")
    - formateur_name: str (IGNORED - server derives this from formateur_id user record)

    IMMUTABLE FIELDS (after creation):
    - session_name, group_id, formateur_id, formateur_name, organization_id, start_time, end_time

    ORG-SCOPING:
    - SuperAdmin: can create in any organization
    - Admin: can create ONLY in own organization (organism_id)
    - Formateur: NOT ALLOWED (use /clone_template_to_session instead)

    Note: Participants are derived from group_id.membres, not from file upload.
    Use CSV import endpoint to add users to a group before creating sessions.

    Validation:
    - end_time must be strictly > start_time (checked at Pydantic level and service level)
    - formateur_id must reference an existing user with Formateur role in the same organization
    """
    return session_service.create_session(
        session_data,
        current_user=current_user,
        formateur_id=str(current_user.id)
    )


@router.get("/all_session/", response_model=list[SessionDisplay])
async def read_all_sessions(
    group_id: str = None,
    status: str = None,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Get all sessions with optional filtering and role-based visibility.

    PHASE 1-SCOPING:
    - SuperAdmin: See all sessions
    - Admin: See only sessions in their organization_id
    - Formateur: See only their own assigned sessions (formateur_id == current_user.id)
    - Formé: See only sessions for groups they're members of (group.membres)

    Query params (applied after visibility filtering):
    - group_id: Filter by group (optional)
    - status: Filter by status "En cours" or "Terminé" (optional)
    """
    return session_service.get_all_sessions(current_user, group_id=group_id, status=status)


@router.get("/get/{session_id}", response_model=SessionDisplay)
async def get_session(
    session_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Get a single session by ID with role-based visibility check.

    PHASE 1-SCOPING:
    - SuperAdmin: Can fetch any session
    - Admin: Can fetch only sessions in their organization_id
    - Formateur: Can fetch only their own assigned sessions
    - Formé: Can fetch only sessions for groups they're members of

    Returns 404 if session doesn't exist OR if not visible to current_user.
    (No 403 to prevent information leakage.)
    """
    return session_service.get_session(current_user, session_id)


@router.put("/update/{session_id}", response_model=SessionDisplay)
async def update_session(
    session_id: str,
    session_update_data: SessionUpdate,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Update session fields (except immutable: session_name, group_id, formateur_name, organization_id).

    Updatable fields:
    - description: str
    - start_time: datetime
    - end_time: datetime
    - status: "En cours" or "Terminé"

    ORG-SCOPING:
    - SuperAdmin: can update any session
    - Admin: can update ONLY sessions in own organization
    - Formateur: can update ONLY own sessions (formateur_id == current_user.id)
    """
    return session_service.update_session(
        session_id,
        session_update_data,
        current_user=current_user
    )


@router.delete("/delete/{session_id}")
async def delete_session(
    session_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Delete a session by ID.

    ORG-SCOPING:
    - SuperAdmin: can delete any session
    - Admin: can delete ONLY sessions in own organization
    - Formateur: can delete ONLY own sessions (formateur_id == current_user.id)
    """
    return session_service.delete_session(session_id, current_user=current_user)


@router.post("/mark_complete/{session_id}", response_model=SessionDisplay)
async def mark_session_complete(
    session_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """Mark a session as complete (status = 'Terminé')"""
    return session_service.mark_session_complete(session_id)
