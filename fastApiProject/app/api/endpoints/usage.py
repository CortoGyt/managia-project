from app.api.dependencies import get_current_user
from app.core.logger import get_logger
from app.crud.usage_crud import UsageCRUD
from app.models.usage_model import UserGlobalUsage
from fastapi import APIRouter, Security

logger = get_logger(__name__)

router = APIRouter()
usage_crud = UsageCRUD()

@router.get("/my-usage", response_model=UserGlobalUsage)
async def get_my_usage(current_user = Security(get_current_user)):
    """
    Returns the global usage summary for the currently authenticated user.

    Aggregates usage data across all media types (LLM, image generation, video generation)
    and returns key metrics such as total cost and token volume.
    """
    return await usage_crud.get_all_user_usage(current_user.email)

@router.get("/my-current-month", response_model=UserGlobalUsage)
async def get_my_current_month_usage(current_user = Security(get_current_user)):
    """
    Returns the current calendar month's usage summary for the authenticated user.

    Filters usage data to only include records created in the current calendar month
    (1st to 1st), aggregating across all media types.
    """
    return await usage_crud.get_current_month_usage(current_user.email)

@router.get("/hierarchy", response_model=dict)
async def get_usage_by_hierarchy(current_user = Security(get_current_user)):
    """
    Returns usage data scoped by the current user's role hierarchy.

    - SuperAdmin: sees usage for ALL users
    - Admin: sees usage for all users in their organisation
    - Formateur: sees usage for all users in their group
    - Formé: sees only their own usage
    """
    return await usage_crud.get_usage_by_role_hierarchy(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=None  # Phase 1: Users now belong to groups via group.membres[], not direct field
    )

@router.get("/hierarchy-options", response_model=dict)
async def get_hierarchy_filtering_options(current_user = Security(get_current_user)):
    """
    Returns the available filtering options for the usage dashboard.

    Scoped by role:
    - SuperAdmin: all organisations, all groups, all users
    - Admin: their organisation, groups in their org, users in their org
    - Formateur: their group, users in their group
    - Formé: only themselves
    """
    logger.info(f"[USAGE OPTIONS] Fetching hierarchy options for user: {current_user.email}, roles: {current_user.roles}")
    result = usage_crud.get_hierarchy_options(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=None  # Phase 1: Users now belong to groups via group.membres[], not direct field
    )
    logger.info(f"[USAGE OPTIONS] Found {len(result.get('available_filters', []))} filter options")
    return result

@router.get("/hierarchy-filtered", response_model=dict)
async def get_usage_by_filter(
    filter_type: str | None = None,
    filter_id: str | None = None,
    current_user = Security(get_current_user)
):
    """
    Returns usage data filtered by a specific entity.

    Filter types:
    - organization: a specific organisation (SuperAdmin and Admin only)
    - group: a specific group (SuperAdmin, Admin of the same org, Formateur of the group)
    - user: a specific user (SuperAdmin, Admin of the org, Formateur of the group, or self)

    If no filter is specified, returns data scoped by the user's role hierarchy.
    """
    logger.info(f"[USAGE FILTERED] Filtering usage for {current_user.email}, filter_type={filter_type}, filter_id={filter_id}")
    result = usage_crud.get_usage_by_filter(
        current_user_email=current_user.email,
        current_user_roles=current_user.roles,
        current_user_organism_id=current_user.organism_id,
        current_user_group_id=None,  # Phase 1: Users now belong to groups via group.membres[], not direct field
        filter_type=filter_type,
        filter_id=filter_id
    )
    logger.info(f"[USAGE FILTERED] Found {len(result.get('details', []))} usage items")
    return result
