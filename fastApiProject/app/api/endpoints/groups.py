from fastapi import APIRouter, HTTPException, Security

from app.api.dependencies import require_roles
from app.models.group_model import GroupCreate, GroupDisplay, GroupUpdate
from app.services.group_service import GroupService


router = APIRouter()
group_service = GroupService()


@router.post("/create", response_model=GroupDisplay, status_code=201)
async def create_group(
    group_data: GroupCreate,
    current_user=Security(require_roles("SuperAdmin", "Admin"))
):
    """
    Create a new group.

    REQUIRED FIELDS in GroupCreate:
    - name: str - Group name (e.g., "Promo 2026 - Data Science")
    - organism_id: str - MongoDB ID of organization

    IMMUTABLE: organism_id cannot be changed after creation
    """
    return group_service.create_group(group_data)


@router.get("/all", response_model=list[GroupDisplay])
async def list_groups(
    organism_id: str = None,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Get all groups with optional organization filtering.

    Query params:
    - organism_id: Filter by organization (optional)
    """
    return group_service.get_all_groups(organism_id=organism_id, current_user=current_user)


@router.get("/{group_id}", response_model=GroupDisplay)
async def get_group(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """Get a single group by ID"""
    return group_service.get_group(group_id, current_user=current_user)


@router.put("/{group_id}", response_model=GroupDisplay)
async def update_group(
    group_id: str,
    group_update_data: GroupUpdate,
    current_user=Security(require_roles("SuperAdmin", "Admin"))
):
    """
    Update group fields (except immutable: organism_id).

    Updatable fields:
    - name: str - Group name
    - membres: List[str] - List of user IDs
    """
    return group_service.update_group(group_id, group_update_data, current_user=current_user)


@router.delete("/{group_id}")
async def delete_group(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin"))
):
    """Delete a group by ID"""
    return group_service.delete_group(group_id, current_user=current_user)


# MEMBER MANAGEMENT

@router.post("/{group_id}/members/{user_id}", response_model=GroupDisplay)
async def add_member(
    group_id: str,
    user_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Add a user to a group.

    IDEMPOTENCE: If user already in group, returns current group state.

    Args:
    - group_id: Group MongoDB ID
    - user_id: User MongoDB ID
    """
    return group_service.add_member(group_id, user_id, current_user=current_user)


@router.delete("/{group_id}/members/{user_id}", response_model=GroupDisplay)
async def remove_member(
    group_id: str,
    user_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Remove a user from a group.

    IDEMPOTENCE: If user not in group, returns current group state.

    Args:
    - group_id: Group MongoDB ID
    - user_id: User MongoDB ID
    """
    return group_service.remove_member(group_id, user_id, current_user=current_user)


@router.get("/{group_id}/members", response_model=dict)
async def get_members(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Get member IDs for a group.

    Returns:
    - group_id: str
    - membres: List[str] - User IDs as strings
    """
    return group_service.get_members(group_id, current_user=current_user)


@router.get("/{group_id}/members/details", response_model=list)
async def list_members_with_details(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Get member details for a group.

    Returns list of member objects with:
    - id: str - User MongoDB ID
    - email: str
    - name: str - Full name (prenom + nom)
    - roles: List[str] - User roles
    """
    return group_service.list_members(group_id, current_user=current_user)
