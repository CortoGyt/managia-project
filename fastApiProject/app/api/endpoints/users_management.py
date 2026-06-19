"""
User Management Endpoints - CRUD operations with role-based access control

SuperAdmin: Can CRUD any users
Admin: Can CRUD users from the same organism
Formateur: Can CRUD users from the same group (group is subdivision of organism)
Formé: No access
"""

from fastapi import APIRouter, HTTPException, status, Security, Request
from fastapi.responses import JSONResponse
from fastApiProject.app.api.dependencies import get_current_user, require_roles
from fastApiProject.app.services.user_service import UserService
from fastApiProject.app.models.users_model import UserCreate, UserDisplay, UserUpdate
from typing import List

router = APIRouter()
user_service = UserService()


def serialize_user_response(user):
    """
    Serialize a UserDisplay object to JSON with field names (not aliases).
    Handles single users or lists of users.
    """
    if isinstance(user, list):
        return [u.model_dump(by_alias=False) if isinstance(u, UserDisplay) else u for u in user]
    elif isinstance(user, UserDisplay):
        return user.model_dump(by_alias=False)
    return user


@router.get("/management/debug/count")
async def debug_user_count(current_user: UserDisplay = Security(require_roles("SuperAdmin"))):
    """Debug endpoint to check user count — SuperAdmin only"""
    all_users = user_service.get_all_users()
    return {"total_users": len(all_users), "message": "Check logs for sample user data"}


@router.get("/management/accessible")
async def get_accessible_users(current_user: UserDisplay = Security(get_current_user)):
    users = user_service.get_accessible_users(current_user.email)
    return JSONResponse(content=serialize_user_response(users))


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
    user = user_service.managed_create_user(current_user.email, user_data)
    return JSONResponse(content=serialize_user_response(user))


@router.put("/management/update/{user_email}")
async def update_managed_user(
    user_email: str,
    user_data: UserUpdate,
    current_user: UserDisplay = Security(get_current_user),
):
    user = user_service.managed_update_user(current_user.email, user_email, user_data)
    return JSONResponse(content=serialize_user_response(user))


@router.delete("/management/delete/{user_email}", response_model=dict)
async def delete_managed_user(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user),
):
    return user_service.managed_delete_user(current_user.email, user_email)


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
    return user_service.managed_send_password_reset(current_user.email, user_email)
