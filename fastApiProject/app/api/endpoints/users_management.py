"""
User Management Endpoints - CRUD operations with role-based access control

SuperAdmin: Can CRUD any users
Admin: Can CRUD users from the same organism
Formateur: Can CRUD users from the same group (group is subdivision of organism)
Formé: No access
"""


from app.api.dependencies import get_current_user, require_roles
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.core.logger import get_logger
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from app.services.user_service import UserService
from fastapi import APIRouter, Request, Security, status
from fastapi.responses import JSONResponse

router = APIRouter()
user_service = UserService()
logger = get_logger(__name__)


def serialize_user_response(user):
    """
    Serialize a UserDisplay object to JSON with field names (not aliases).
    Handles single users or lists of users.
    """
    if isinstance(user, list):
        result = []
        for u in user:
            if isinstance(u, UserDisplay):
                result.append(u.model_dump(by_alias=False))
            else:
                result.append(u)
        return result
    elif isinstance(user, UserDisplay):
        return user.model_dump(by_alias=False)
    return user


@router.get("/management/debug/count")
async def debug_user_count(current_user: UserDisplay = Security(require_roles("SuperAdmin"))):
    """Debug endpoint to check user count   SuperAdmin only"""
    all_users = user_service.get_all_users()
    return {"total_users": len(all_users), "message": "Check logs for sample user data"}


@router.get("/management/accessible")
async def get_accessible_users(current_user: UserDisplay = Security(get_current_user)):
    """Get users accessible to current user with enhanced details (organization and groups)."""
    users = user_service.get_accessible_users_enhanced(current_user.email)
    return JSONResponse(content=serialize_user_response(users))


@router.get("/management/formaturs", response_model=list[UserDisplay])
async def get_formaturs(
    organism_id: str | None = None,
    current_user: UserDisplay = Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Get all users with Formateur role, optionally filtered by organism_id.

    - SuperAdmin: can fetch formaturs from any organization (or all if no organism_id)
    - Admin: can fetch formaturs from their own organization (organism_id param ignored, uses their own)
    - Formateur: can fetch formaturs from their own organization (organism_id param ignored)

    Returns: List of UserDisplay objects with Formateur role
    """
    formaturs = user_service.get_formaturs_by_organism(current_user, organism_id)
    return JSONResponse(content=serialize_user_response(formaturs))


@router.post("/management/create", status_code=status.HTTP_201_CREATED)
async def create_managed_user(
    user_data: UserCreate,
    request: Request,
    current_user: UserDisplay = Security(get_current_user),
):
    # If organism_id not provided in body, use from X-Organism-ID header
    if not user_data.organism_id:
        org_id = request.headers.get("X-Organism-ID")
        if org_id:
            user_data.organism_id = org_id

    try:
        user = user_service.managed_create_user(current_user.email, user_data)
        audit_msg = build_audit_log(
            action=AuditAction.USER_CREATE,
            actor_email=current_user.email,
            target=user_data.email,
            org_id=user_data.organism_id,
            details={"role": user_data.role if hasattr(user_data, 'role') else "N/A"},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return JSONResponse(content=serialize_user_response(user), status_code=status.HTTP_201_CREATED)
    except Exception as e:
        # INTENTIONAL: broad catch to guarantee audit log entry before re-raise; exception type/detail preserved unchanged via bare raise
        audit_msg = build_audit_log(
            action=AuditAction.USER_CREATE,
            actor_email=current_user.email,
            target=user_data.email,
            org_id=user_data.organism_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.put("/management/update/{user_email}")
async def update_managed_user(
    user_email: str,
    user_data: UserUpdate,
    current_user: UserDisplay = Security(get_current_user),
):
    try:
        user = user_service.managed_update_user(current_user.email, user_email, user_data)
        # Capture which fields were updated
        updated_fields = []
        for k, v in user_data.model_dump(exclude_unset=True).items():
            if v is not None:
                updated_fields.append(k)
        audit_msg = build_audit_log(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            details={"fields_changed": ",".join(updated_fields)},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return JSONResponse(content=serialize_user_response(user))
    except Exception as e:
        # INTENTIONAL: broad catch to guarantee audit log entry before re-raise; exception type/detail preserved unchanged via bare raise
        audit_msg = build_audit_log(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.delete("/management/delete/{user_email}", response_model=dict)
async def delete_managed_user(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user),
):
    try:
        result = user_service.managed_delete_user(current_user.email, user_email)
        audit_msg = build_audit_log(
            action=AuditAction.USER_DELETE,
            actor_email=current_user.email,
            target=user_email,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except Exception as e:
        # INTENTIONAL: broad catch to guarantee audit log entry before re-raise; exception type/detail preserved unchanged via bare raise
        audit_msg = build_audit_log(
            action=AuditAction.USER_DELETE,
            actor_email=current_user.email,
            target=user_email,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.post("/management/set_inactive/{user_email}", response_model=dict)
async def set_managed_user_inactive(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user),
):
    try:
        result = user_service.managed_set_user_inactive(current_user.email, user_email)
        audit_msg = build_audit_log(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            details={"field_changed": "is_active", "new_value": False},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except Exception as e:
        # INTENTIONAL: broad catch to guarantee audit log entry before re-raise; exception type/detail preserved unchanged via bare raise
        audit_msg = build_audit_log(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            details={"field_changed": "is_active"},
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.get("/management/user/{user_email}")
async def get_managed_user(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user),
):
    user = user_service.managed_get_user(current_user.email, user_email)
    return JSONResponse(content=serialize_user_response(user))


@router.post("/management/send-password-reset/{user_email}", response_model=dict)
async def send_password_reset_email(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user),
):
    try:
        result = user_service.managed_send_password_reset(current_user.email, user_email)
        audit_msg = build_audit_log(
            action=AuditAction.USER_PASSWORD_RESET,
            actor_email=current_user.email,
            target=user_email,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except Exception as e:
        # INTENTIONAL: broad catch to guarantee audit log entry before re-raise; exception type/detail preserved unchanged via bare raise
        audit_msg = build_audit_log(
            action=AuditAction.USER_PASSWORD_RESET,
            actor_email=current_user.email,
            target=user_email,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise
