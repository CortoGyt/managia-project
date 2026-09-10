from datetime import datetime, timezone
from typing import Any

from app.api.dependencies import get_current_user, require_roles
from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from app.models.session_model import SessionCreate, SessionDisplay, SessionUpdate
from app.services.model_rights_resolver import resolve_model_rights
from app.services.model_service import ModelService
from app.services.session_service import SessionService
from bson.errors import InvalidId
from fastapi import APIRouter, HTTPException, Query, Security, status

logger = get_logger(__name__)


def group_models_by_type(enriched_models: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """
    Pure function: Group models by type, omit empty type keys.

    Args:
        enriched_models: List of dicts, each with keys:
            - model_id (str)
            - type (str: 'text', 'image', or 'video')
            - display_name (str)
            - (any other fields passed through unchanged)

    Returns:
        Dict mapping type to list of models. Example:
            {
                "text": [
                    {"model_id": "gpt-4o-mini", "display_name": "GPT-4o Mini"},
                    {"model_id": "mistral-small", "display_name": "Mistral Small"}
                ],
                "video": [
                    {"model_id": "amazon-nova-reel-1-0", "display_name": "Amazon Nova Reel 1.0"}
                ]
            }

        Empty types are omitted (e.g., if no image models, "image" key absent).
        If enriched_models is empty, returns {} (empty dict, not None).
    """
    grouped = {}
    for model in enriched_models:
        model_type = model.get("type", "text")
        if model_type not in grouped:
            grouped[model_type] = []
        grouped[model_type].append(model)
    return grouped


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
    group_id: str | None = None,
    status: str | None = None,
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


@router.get("/model-rights", tags=["model-rights"])
async def get_model_rights(
    user_id: str = Query(..., description="User MongoDB ID"),
    timestamp: str = Query(None, description="Query timestamp (ISO format). Defaults to current time."),
    current_user=Security(get_current_user)
):
    """
    Resolve accessible AI models for a user at a given timestamp.

    Based on the model rights resolver:
    - Finds sessions overlapping the timestamp
    - Filters to sessions where user is a group member
    - Returns union of model_allocation from matching sessions

    Query params:
    - user_id (required): User MongoDB ID
    - timestamp (optional): ISO-8601 datetime. Defaults to current time.

    Returns:
    - List of model IDs accessible to the user at that timestamp

    Auth:
    - Any authenticated user can query rights (no specific role requirement)
    """
    try:
        # Parse timestamp if provided, otherwise use current time
        if timestamp:
            # Handle both ISO format with and without timezone info
            try:
                ts = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            except ValueError:
                ts = datetime.fromisoformat(timestamp)
        else:
            ts = datetime.now(timezone.utc)

        # Get MongoDB database from connector
        mongo = MongoAccess()
        db = mongo.db  # Get the database object, not the client

        # Lookup the SUBJECT user (not the caller) from the database
        from bson import ObjectId
        users_col = db["users_db"]
        try:
            user_obj_id = ObjectId(user_id)
        except (InvalidId, TypeError):
            logger.warning(f"Invalid user_id format for model rights lookup: {user_id}")
            subject_user = None
        else:
            subject_user = users_col.find_one({"_id": user_obj_id})

        # Extract subject user's roles and org_id, or use None if not found
        subject_roles = subject_user.get("roles") if subject_user else None
        subject_org_id = str(subject_user.get("organism_id")) if (subject_user and subject_user.get("organism_id")) else None

        # Call resolve_model_rights with SUBJECT's roles/org, not caller's
        model_ids = resolve_model_rights(
            user_id=user_id,
            timestamp=ts,
            db_client=db,
            user_roles=subject_roles,
            user_org_id=subject_org_id
        )

        # Return as JSON list
        return {"model_ids": sorted(model_ids)}

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid timestamp format: {e!s}"
        )
    except Exception:
        logger.exception("Error resolving model rights")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error resolving model rights"
        )


@router.get("/available-models", tags=["model-rights"])
async def get_available_models(
    timestamp: str = Query(None, description="Query timestamp (ISO format). Defaults to current time."),
    current_user=Security(get_current_user)
) -> dict[str, list[dict[str, Any]]]:
    """
    Resolve available AI models for the authenticated user at a given timestamp, grouped by type.

    Workflow:
    1. Parse timestamp (default to now)
    2. Call resolve_model_rights() for current user to get Set[str] of accessible model_ids
    3. Batch-query models_config_db to get {model_id, type, display_name} for each
    4. Call group_models_by_type() to organize into type-keyed structure
    5. Return grouped dict with empty types omitted

    Query params:
    - timestamp (optional): ISO-8601 datetime. Defaults to current time.

    Returns:
    - Dict with type keys ("text", "image", "video"), each mapping to list of
      {model_id, display_name} objects. Empty types omitted.
      If no models resolved, returns empty dict {}.
      Example response:
      {
        "text": [
          {"model_id": "gpt-4o-mini", "display_name": "GPT-4o Mini"},
          {"model_id": "mistral-small", "display_name": "Mistral Small"}
        ],
        "video": [
          {"model_id": "amazon-nova-reel-1-0", "display_name": "Amazon Nova Reel 1.0"}
        ]
      }

    Auth:
    - Authenticated user (current_user is required)
    - Returns models accessible to the calling user only (not queryable for other users)

    Raises:
    - HTTPException 400 if timestamp format invalid
    - HTTPException 500 if DB query fails
    """
    try:
        # Parse timestamp if provided, otherwise use current time
        if timestamp:
            # Handle both ISO format with and without timezone info
            try:
                ts = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            except ValueError:
                ts = datetime.fromisoformat(timestamp)
        else:
            ts = datetime.now(timezone.utc)

        # Get MongoDB database from connector
        mongo = MongoAccess()
        db = mongo.db

        # Resolve model rights for current user
        user_id = str(current_user.id)
        model_ids = resolve_model_rights(
            user_id=user_id,
            timestamp=ts,
            db_client=db,
            user_roles=current_user.roles,
            user_org_id=str(current_user.organism_id) if current_user.organism_id else None
        )

        # Early exit if no models
        if not model_ids:
            return {}

        # Get all active models with type/display_name filled from FALLBACK_MODELS
        model_service = ModelService()
        all_active_models = model_service.get_active_models()

        # Filter to only those in model_ids, and validate type with logging
        enriched_models = []
        for model in all_active_models:
            if model.get("id") in model_ids:
                model_type = model.get("type")

                # Log warning if type is missing or unexpected
                if not model_type or model_type not in ("text", "image", "video"):
                    logger.warning(
                        f"Model {model.get('model_id')}: type field missing or invalid "
                        f"(got {model_type!r}), defaulting to 'text'"
                    )
                    model_type = "text"

                enriched_models.append({
                    "model_id": model.get("model_id"),
                    "type": model_type,
                    "display_name": model.get("display_name", model.get("model_id"))
                })

        # Group and return
        return group_models_by_type(enriched_models)

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid timestamp format: {e!s}"
        )
    except Exception as e:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error resolving available models: {e!s}"
        )
