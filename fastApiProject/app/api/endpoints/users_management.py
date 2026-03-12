"""
User Management Endpoints - CRUD operations with role-based access control

SuperAdmin: Can CRUD any users
Admin/Formateur: Can CRUD users in same organisation
Formé: No access
"""

from fastapi import APIRouter, Depends, HTTPException, status, Security
from app.api.dependencies import get_current_user, check_user_role
from app.crud.users_crud import UserCRUD
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from typing import List

router = APIRouter()
user_crud = UserCRUD()


def prepare_user_response(users_data):
    """Convert user data and build UserDisplay models - converts _id to id"""
    if isinstance(users_data, dict):
        users_data = [users_data]
    
    results = []
    for user in users_data:
        # Make a copy to avoid modifying original
        user_copy = user.copy() if isinstance(user, dict) else dict(user)
        # Rename _id to id for response
        if '_id' in user_copy:
            user_copy['id'] = str(user_copy.pop('_id'))
        results.append(UserDisplay(**user_copy))
    return results[0] if len(results) == 1 else results


@router.get("/management/debug/count")
async def debug_user_count():
    """Debug endpoint to check user count and sample data"""
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    all_users = user_crud.get_all_users()
    logger.info(f"[DEBUG] Total users in DB: {len(all_users)}")
    
    if all_users:
        sample = all_users[0].copy()
        sample['_id'] = str(sample.get('_id'))
        logger.info(f"[DEBUG] First user: {sample}")
    
    return {
        "total_users": len(all_users),
        "message": "Check logs for sample user data"
    }


@router.get("/management/accessible", response_model=List[UserDisplay])
async def get_accessible_users(current_user: UserDisplay = Security(get_current_user)):
    """
    Get users accessible by the current user based on their role.
    
    - SuperAdmin: All users
    - Formateur/Admin: Users in same organism
    - Formé: Only self
    - Others: Forbidden
    
    Returns:
        List[UserDisplay]: List of accessible users
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    try:
        # Get current user with full details including organism_id
        if not current_user:
            logger.error("[USER MGMT] Current user is None")
            raise HTTPException(status_code=401, detail="Not authenticated")
        
        logger.info(f"[USER MGMT] Fetching users for: {current_user.email}")
        
        current_user_obj = user_crud.get_user_by_email(current_user.email)
        logger.info(f"[USER MGMT] Current user object: {current_user_obj}")
        
        if not current_user_obj:
            logger.error(f"[USER MGMT] User not found in DB: {current_user.email}")
            raise HTTPException(status_code=404, detail="Current user not found in database")
        
        user_roles = current_user_obj.get("roles", [])
        logger.info(f"[USER MGMT] User roles: {user_roles}, Type: {type(user_roles)}")
        
        # SuperAdmin: returns all users
        if "SuperAdmin" in user_roles:
            users = user_crud.get_all_users()
            logger.info(f"[USER MGMT] SuperAdmin - Total users in DB: {len(users)}")
            if users:
                logger.info(f"[USER MGMT] First user sample: {users[0]}")
            result = prepare_user_response(users)
            logger.info(f"[USER MGMT] Returning {len(result) if isinstance(result, list) else 1} users to client")
            return result
        
        # Formateur/Admin: returns users in same organism
        elif any(role in user_roles for role in ["Formateur", "Admin"]):
            current_organism = current_user_obj.get("organism_id")
            logger.info(f"[USER MGMT] Admin/Formateur - Org: {current_organism}")
            
            if not current_organism:
                raise HTTPException(status_code=400, detail="Current user has no organization")
            
            users = user_crud.get_all_users()
            filtered_users = [
                user for user in users 
                if user.get("organism_id") == current_organism
            ]
            logger.info(f"[USER MGMT] Admin/Formateur - Filtered to {len(filtered_users)} users")
            return prepare_user_response(filtered_users)
        
        # Formé: can only see themselves
        elif "Formé" in user_roles:
            logger.info(f"[USER MGMT] Formé - Returning only self")
            users_result = prepare_user_response([current_user_obj])
            return users_result if isinstance(users_result, list) else [users_result]
        
        else:
            logger.error(f"[USER MGMT] No matching role for: {user_roles}")
            raise HTTPException(status_code=403, detail="Not authorized to view users")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[USER MGMT] Unexpected error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@router.post("/management/create", response_model=UserDisplay, status_code=status.HTTP_201_CREATED)
async def create_managed_user(
    user_data: UserCreate,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Create a new user with role-based permission validation.
    
    - SuperAdmin: Can create any user
    - Formateur/Admin: Can only create users in their organization
    - Others: Forbidden
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    try:
        logger.info(f"[USER MGMT CREATE] Starting user creation for: {user_data.email}")
        
        current_user_obj = user_crud.get_user_by_email(current_user.email)
        logger.info(f"[USER MGMT CREATE] Current user found: {current_user_obj is not None}")
        
        if not current_user_obj:
            raise HTTPException(status_code=404, detail="Current user not found")
        
        logger.info(f"[USER MGMT CREATE] Current user roles: {current_user_obj.get('roles', [])}")
        
        # SuperAdmin: no restrictions
        if "SuperAdmin" not in current_user_obj.get("roles", []):
            logger.info(f"[USER MGMT CREATE] User is not SuperAdmin, checking other roles")
            # Formateur/Admin: must create in same organism
            if any(role in current_user_obj.get("roles", []) for role in ["Formateur", "Admin"]):
                logger.info(f"[USER MGMT CREATE] User is Formateur/Admin")
                if user_data.organism_id != current_user_obj.get("organism_id"):
                    logger.warning(f"[USER MGMT CREATE] Org mismatch: {user_data.organism_id} != {current_user_obj.get('organism_id')}")
                    raise HTTPException(
                        status_code=403,
                        detail="Can only create users in your organization"
                    )
            else:
                logger.warning(f"[USER MGMT CREATE] User lacks required role")
                raise HTTPException(status_code=403, detail="Not authorized to create users")
        
        logger.info(f"[USER MGMT CREATE] Permission check passed")
        
        # Check if user already exists (use direct DB query to avoid 404 exception)
        from app.connector.connectorBDD import MongoAccess
        db_users = MongoAccess().users_collection
        
        logger.info(f"[USER MGMT CREATE] Checking if user exists: {user_data.email}")
        existing_user = db_users.find_one({'email': user_data.email})
        logger.info(f"[USER MGMT CREATE] User exists: {existing_user is not None}")
        if existing_user:
            raise HTTPException(status_code=400, detail="User already exists")
        
        logger.info(f"[USER MGMT CREATE] Creating user: {user_data.email}")
        new_user = user_crud.create_user(user_data)
        logger.info(f"[USER MGMT CREATE] User created successfully: {new_user.get('email')}")
        
        result = prepare_user_response(new_user)
        logger.info(f"[USER MGMT CREATE] Prepared response: {type(result).__name__}")
        return result
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[USER MGMT CREATE] Error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@router.put("/management/update/{user_email}", response_model=UserDisplay)
async def update_managed_user(
    user_email: str,
    user_data: UserUpdate,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Update a user with role-based permission validation.
    
    - SuperAdmin: Can update any user
    - Formateur/Admin: Can only update users in their organization
    - Others: Forbidden
    """
    
    current_user_obj = user_crud.get_user_by_email(current_user.email)
    target_user = user_crud.get_user_by_email(user_email)
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # SuperAdmin: no restrictions
    if "SuperAdmin" not in current_user_obj.get("roles", []):
        # Formateur/Admin: must update user in same organism
        if any(role in current_user_obj.get("roles", []) for role in ["Formateur", "Admin"]):
            if target_user.get("organism_id") != current_user_obj.get("organism_id"):
                raise HTTPException(
                    status_code=403,
                    detail="Can only update users in your organization"
                )
        else:
            raise HTTPException(status_code=403, detail="Not authorized to update users")
    
    updated_user = user_crud.update_user(user_email, user_data)
    return prepare_user_response(updated_user)


@router.delete("/management/delete/{user_email}", response_model=dict)
async def delete_managed_user(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Delete a user with role-based permission validation.
    
    - SuperAdmin: Can delete any user
    - Formateur/Admin: Can only delete users in their organization
    - Others: Forbidden
    """
    
    current_user_obj = user_crud.get_user_by_email(current_user.email)
    target_user = user_crud.get_user_by_email(user_email)
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # SuperAdmin: no restrictions
    if "SuperAdmin" not in current_user_obj.get("roles", []):
        # Formateur/Admin: must delete user in same organism
        if any(role in current_user_obj.get("roles", []) for role in ["Formateur", "Admin"]):
            if target_user.get("organism_id") != current_user_obj.get("organism_id"):
                raise HTTPException(
                    status_code=403,
                    detail="Can only delete users in your organization"
                )
        else:
            raise HTTPException(status_code=403, detail="Not authorized to delete users")
    
    # Prevent deleting the current user
    if user_email == current_user.email:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    
    # Use the ObjectId from the target user instead of email
    success = user_crud.delete_user(str(target_user.get("_id")))
    if not success:
        raise HTTPException(status_code=400, detail="Failed to delete user")
    
    return {"success": True, "message": f"User {user_email} deleted successfully"}


@router.get("/management/user/{user_email}", response_model=UserDisplay)
async def get_managed_user(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Get a specific user's details with access control.
    
    - SuperAdmin: Can get any user
    - Formateur/Admin: Can only get users in their organization
    - Others: Can only get themselves
    """
    
    current_user_obj = user_crud.get_user_by_email(current_user.email)
    target_user_obj = user_crud.get_user_by_email(user_email)
    
    if not target_user_obj:
        raise HTTPException(status_code=404, detail="User not found")
    
    # SuperAdmin: no restrictions
    if "SuperAdmin" not in current_user_obj.get("roles", []):
        # Formateur/Admin: must access user in same organism
        if any(role in current_user_obj.get("roles", []) for role in ["Formateur", "Admin"]):
            if target_user_obj.get("organism_id") != current_user_obj.get("organism_id"):
                raise HTTPException(status_code=403, detail="Access denied")
        # Others: can only access themselves
        elif user_email != current_user.email:
            raise HTTPException(status_code=403, detail="Access denied")
    
    return prepare_user_response(target_user_obj)
