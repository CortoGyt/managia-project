"""
User Management Endpoints - CRUD operations with role-based access control

SuperAdmin: Can CRUD any users
Admin: Can CRUD users from the same organism
Formateur: Can CRUD users from the same group (group is subdivision of organism)
Formé: No access
"""

from fastapi import APIRouter, Depends, HTTPException, status, Security
from app.api.dependencies import get_current_user, check_user_role
from app.crud.users_crud import UserCRUD
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from typing import List

router = APIRouter()
user_crud = UserCRUD()

# Define role hierarchy: higher index = higher priority
ROLE_HIERARCHY = {
    "Formé": 0,
    "Formateur": 1,
    "Admin": 2,
    "SuperAdmin": 3
}

def check_role_hierarchy(current_user_roles: List[str], target_user_roles: List[str]):
    """
    Verify that the current user's role hierarchy allows managing the target user.
    
    - SuperAdmin (3): Can manage any role
    - Admin (2): Can manage Admin (2), Formateur (1), Formé (0) - NOT SuperAdmin (3)
    - Formateur (1): Can manage Formateur (1), Formé (0) - NOT Admin (2), NOT SuperAdmin (3)
    - Formé (0): Cannot manage any role
    
    Raises HTTPException if not authorized.
    """
    # Get max role hierarchy level for current user
    current_max = max([ROLE_HIERARCHY.get(role, -1) for role in current_user_roles], default=-1)
    
    # Get max role hierarchy level for target user
    target_max = max([ROLE_HIERARCHY.get(role, -1) for role in target_user_roles], default=-1)
    
    # Current user must have equal or higher priority than target user
    if current_max < target_max:
        raise HTTPException(
            status_code=403, 
            detail=f"Not authorized to manage users with role(s): {target_user_roles}"
        )


def prepare_user_response(users_data):
    """Convert user data and build UserDisplay models - converts _id to id"""
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    if users_data is None:
        return None
    
    if isinstance(users_data, dict):
        users_data = [users_data]
    
    results = []
    for user in users_data:
        # Make a copy to avoid modifying original
        user_copy = user.copy() if isinstance(user, dict) else dict(user)
        
        # Skip incomplete user documents that don't have required fields
        if not user_copy.get('email') or not user_copy.get('hashed_password'):
            logger.warning(f"[USER MGMT] Skipping incomplete user document: {user_copy.get('_id', 'unknown')}")
            continue
        
        # Rename _id to id for response
        if '_id' in user_copy:
            user_copy['id'] = str(user_copy.pop('_id'))
        
        # Convert ObjectId fields to strings for Pydantic validation
        if "organism_id" in user_copy and user_copy["organism_id"]:
            from bson import ObjectId
            if isinstance(user_copy["organism_id"], ObjectId):
                user_copy["organism_id"] = str(user_copy["organism_id"])
        if "group_id" in user_copy and user_copy["group_id"]:
            from bson import ObjectId
            if isinstance(user_copy["group_id"], ObjectId):
                user_copy["group_id"] = str(user_copy["group_id"])
        
        try:
            results.append(UserDisplay(**user_copy))
        except Exception as e:
            logger.warning(f"[USER MGMT] Failed to convert user document: {e}")
            continue
    
    return results[0] if len(results) == 1 else results


@router.get("/management/debug/count")
async def debug_user_count(current_user: UserDisplay = Security(get_current_user)):
    """Debug endpoint to check user count — SuperAdmin only"""
    from app.core.logger import get_logger
    logger = get_logger(__name__)

    if "SuperAdmin" not in (current_user.roles or []):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="SuperAdmin only")

    all_users = user_crud.get_all_users()
    logger.info(f"[DEBUG] Total users in DB: {len(all_users)}")

    return {
        "total_users": len(all_users),
        "message": "Check logs for sample user data"
    }


@router.get("/management/accessible", response_model=List[UserDisplay])
async def get_accessible_users(current_user: UserDisplay = Security(get_current_user)):
    """
    Get users accessible by the current user based on their role.
    
    - SuperAdmin: All users
    - Admin: Users in same organism
    - Formateur: Users in same group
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

        if not current_user_obj:
            logger.error(f"[USER MGMT] User not found in DB: {current_user.email}")
            raise HTTPException(status_code=404, detail="Current user not found in database")
        
        user_roles = current_user_obj.get("roles", [])
        logger.info(f"[USER MGMT] User roles: {user_roles}, Type: {type(user_roles)}")
        
        # SuperAdmin: returns all users
        if "SuperAdmin" in user_roles:
            users = user_crud.get_all_users()
            logger.info(f"[USER MGMT] SuperAdmin - Total users in DB: {len(users)}")
            result = prepare_user_response(users)
            logger.info(f"[USER MGMT] Returning {len(result) if isinstance(result, list) else 1} users to client")
            return result
        
        # Admin: returns users in same organism (excluding SuperAdmin users)
        elif "Admin" in user_roles:
            current_organism = current_user_obj.get("organism_id")
            logger.info(f"[USER MGMT] Admin - Org: {current_organism}")
            
            if not current_organism:
                raise HTTPException(status_code=400, detail="Current user has no organization")
            
            users = user_crud.get_all_users()
            filtered_users = [
                user for user in users 
                if user.get("organism_id") == current_organism
                and "SuperAdmin" not in user.get("roles", [])
            ]
            logger.info(f"[USER MGMT] Admin - Filtered to {len(filtered_users)} users in organization (excluding SuperAdmin)")
            return prepare_user_response(filtered_users)
        
        # Formateur: returns users in same group (excluding SuperAdmin and Admin users)
        elif "Formateur" in user_roles:
            current_group = current_user_obj.get("group_id")
            logger.info(f"[USER MGMT] Formateur - Group: {current_group}")
            
            if not current_group:
                raise HTTPException(status_code=400, detail="Current user has no group assigned")
            
            users = user_crud.get_all_users()
            filtered_users = [
                user for user in users 
                if user.get("group_id") == current_group
                and "SuperAdmin" not in user.get("roles", [])
                and "Admin" not in user.get("roles", [])
            ]
            logger.info(f"[USER MGMT] Formateur - Filtered to {len(filtered_users)} users in group (excluding SuperAdmin and Admin)")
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
        # TODO: replace str(e) with generic message before prod
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@router.post("/management/create", response_model=UserDisplay, status_code=status.HTTP_201_CREATED)
async def create_managed_user(
    user_data: UserCreate,
    current_user: UserDisplay = Security(get_current_user),
    send_password_reset: bool = True
):
    """
    Create a new user with role-based permission validation.
    
    - SuperAdmin: Can create any user
    - Admin: Can only create users in their organization
    - Formateur: Can only create users in their group
    - Others: Forbidden
    
    If no password is provided, user is created with PENDING status and a password reset
    email is sent automatically (unless send_password_reset=False).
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
            # Admin: must create in same organism
            if "Admin" in current_user_obj.get("roles", []):
                logger.info(f"[USER MGMT CREATE] User is Admin")
                if user_data.organism_id != current_user_obj.get("organism_id"):
                    logger.warning(f"[USER MGMT CREATE] Org mismatch: {user_data.organism_id} != {current_user_obj.get('organism_id')}")
                    raise HTTPException(
                        status_code=403,
                        detail="Can only create users in your organization"
                    )
            # Formateur: must create in same group
            elif "Formateur" in current_user_obj.get("roles", []):
                logger.info(f"[USER MGMT CREATE] User is Formateur")
                if user_data.group_id != current_user_obj.get("group_id"):
                    logger.warning(f"[USER MGMT CREATE] Group mismatch: {user_data.group_id} != {current_user_obj.get('group_id')}")
                    raise HTTPException(
                        status_code=403,
                        detail="Can only create users in your group"
                    )
            else:
                logger.warning(f"[USER MGMT CREATE] User lacks required role")
                raise HTTPException(status_code=403, detail="Not authorized to create users")
        
        logger.info(f"[USER MGMT CREATE] Permission check passed")
        
        # Check role hierarchy: user can only create users at same level or below
        target_roles = user_data.roles if user_data.roles else ["Formé"]
        check_role_hierarchy(current_user_obj.get("roles", []), target_roles)
        logger.info(f"[USER MGMT CREATE] Role hierarchy check passed")
        
        # Extra security: Explicitly prevent non-SuperAdmin from creating SuperAdmin users
        if "SuperAdmin" in target_roles and "SuperAdmin" not in current_user_obj.get("roles", []):
            logger.warning(f"[USER MGMT CREATE] Attempted to create SuperAdmin by non-SuperAdmin: {current_user.email}")
            raise HTTPException(status_code=403, detail="Not authorized to create SuperAdmin users")
        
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
        
        # If no password was provided, send password reset email
        if not user_data.password and send_password_reset:
            logger.info(f"[USER MGMT CREATE] Sending password reset email to: {user_data.email}")
            try:
                import json
                import requests
                from datetime import timedelta
                from app.auth.oauth2 import create_session_token
                import os
                
                mailgun_key = os.environ.get('MAILGUN_API_KEY')
                domain_name = "mail.ai-explorer.tech"
                
                if mailgun_key:
                    # Create a session token for password reset
                    expires = timedelta(days=1)
                    session_token = create_session_token(email=user_data.email, session_name="password_reset", expires_delta=expires)
                    
                    # Create password reset link
                    reset_link = f"https://ai-explorer.tech/sign-up?session_token={session_token}"
                    
                    # Send email via Mailgun
                    response = requests.post(
                        f"https://api.eu.mailgun.net/v3/{domain_name}/messages",
                        auth=("api", mailgun_key),
                        data={
                            "from": f"Ai Explorer's team <postmaster@{domain_name}>",
                            "to": user_data.email,
                            "subject": "Configurer votre mot de passe - Bienvenue",
                            "template": "password_reset_template",
                            "h:X-Mailgun-Variables": json.dumps({
                                "reset_link": reset_link,
                                "email": user_data.email
                            })
                        }
                    )
                    
                    if response.status_code == 200:
                        logger.info(f"[USER MGMT CREATE] Password reset email sent successfully to: {user_data.email}")
                    else:
                        logger.warning(f"[USER MGMT CREATE] Failed to send password reset email: {response.text}")
                else:
                    logger.warning("[USER MGMT CREATE] MAILGUN_API_KEY not set, skipping email")
                    
            except Exception as e:
                logger.error(f"[USER MGMT CREATE] Error sending password reset email: {str(e)}", exc_info=True)
                # Don't fail the user creation if email sending fails
        
        result = prepare_user_response(new_user)
        logger.info(f"[USER MGMT CREATE] Prepared response: {type(result).__name__}")
        return result
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[USER MGMT CREATE] Error: {str(e)}", exc_info=True)
        # TODO: replace str(e) with generic message before prod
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
    - Admin: Can only update users in their organization
    - Formateur: Can only update users in their group
    - Others: Forbidden
    """
    
    current_user_obj = user_crud.get_user_by_email(current_user.email)
    target_user = user_crud.get_user_by_email(user_email)
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Extra security: Explicitly prevent non-SuperAdmin from managing SuperAdmin users
    if "SuperAdmin" in target_user.get("roles", []) and "SuperAdmin" not in current_user_obj.get("roles", []):
        raise HTTPException(status_code=403, detail="Not authorized to manage SuperAdmin users")
    
    # SuperAdmin: no restrictions
    if "SuperAdmin" not in current_user_obj.get("roles", []):
        # Admin: must update user in same organism
        if "Admin" in current_user_obj.get("roles", []):
            if target_user.get("organism_id") != current_user_obj.get("organism_id"):
                raise HTTPException(
                    status_code=403,
                    detail="Can only update users in your organization"
                )
        # Formateur: must update user in same group
        elif "Formateur" in current_user_obj.get("roles", []):
            if target_user.get("group_id") != current_user_obj.get("group_id"):
                raise HTTPException(
                    status_code=403,
                    detail="Can only update users in your group"
                )
        else:
            raise HTTPException(status_code=403, detail="Not authorized to update users")
    
    # Check role hierarchy: user can only update users at same level or below
    target_roles = target_user.get("roles", ["Formé"])
    check_role_hierarchy(current_user_obj.get("roles", []), target_roles)
    
    updated_user = user_crud.update_user(user_email, user_data)
    return prepare_user_response(updated_user)


@router.delete("/management/delete/{user_email}", response_model=dict)
async def delete_managed_user(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Delete a user with role-based permission validation.
    
    - SuperAdmin: Can delete any user (including other SuperAdmins)
    - Admin: Can only delete users in their organization (NOT SuperAdmin)
    - Formateur: Can only delete users in their group (NOT SuperAdmin)
    - Others: Forbidden
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)

    current_user_obj = user_crud.get_user_by_email(current_user.email)
    target_user = user_crud.get_user_by_email(user_email)
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Extra security: Explicitly prevent non-SuperAdmin from deleting SuperAdmin users
    if "SuperAdmin" in target_user.get("roles", []) and "SuperAdmin" not in current_user_obj.get("roles", []):
        logger.warning(f"[USER MGMT DELETE] Attempted to delete SuperAdmin by {current_user.email} with role {current_user_obj.get('roles')}")
        raise HTTPException(status_code=403, detail="Not authorized to delete SuperAdmin users")
    
    # Check role hierarchy: user can only delete users at same level or below
    target_roles = target_user.get("roles", ["Formé"])
    check_role_hierarchy(current_user_obj.get("roles", []), target_roles)
    
    # SuperAdmin: no restrictions
    if "SuperAdmin" not in current_user_obj.get("roles", []):
        # Admin: must delete user in same organism
        if "Admin" in current_user_obj.get("roles", []):
            if target_user.get("organism_id") != current_user_obj.get("organism_id"):
                raise HTTPException(
                    status_code=403,
                    detail="Can only delete users in your organization"
                )
        # Formateur: must delete user in same group
        elif "Formateur" in current_user_obj.get("roles", []):
            if target_user.get("group_id") != current_user_obj.get("group_id"):
                raise HTTPException(
                    status_code=403,
                    detail="Can only delete users in your group"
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
    - Admin: Can only get users in their organization
    - Formateur: Can only get users in their group
    - Others: Can only get themselves
    """
    
    current_user_obj = user_crud.get_user_by_email(current_user.email)
    target_user_obj = user_crud.get_user_by_email(user_email)
    
    if not target_user_obj:
        raise HTTPException(status_code=404, detail="User not found")
    
    # SuperAdmin: no restrictions
    if "SuperAdmin" not in current_user_obj.get("roles", []):
        # Admin: must access user in same organism
        if "Admin" in current_user_obj.get("roles", []):
            if target_user_obj.get("organism_id") != current_user_obj.get("organism_id"):
                raise HTTPException(status_code=403, detail="Access denied")
        # Formateur: must access user in same group
        elif "Formateur" in current_user_obj.get("roles", []):
            if target_user_obj.get("group_id") != current_user_obj.get("group_id"):
                raise HTTPException(status_code=403, detail="Access denied")
        # Others: can only access themselves
        elif user_email != current_user.email:
            raise HTTPException(status_code=403, detail="Access denied")
    
    return prepare_user_response(target_user_obj)


@router.post("/management/send-password-reset/{user_email}", response_model=dict)
async def send_password_reset_email(
    user_email: str,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Send a password reset email to a user.
    
    - SuperAdmin: Can send password reset to any user
    - Admin: Can send password reset to users in their organization
    - Formateur: Can send password reset to users in their group
    - Others: Forbidden
    
    The user will receive an email with a link to reset their password.
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    try:
        logger.info(f"[USER MGMT] Attempting to send password reset to: {user_email}")
        
        current_user_obj = user_crud.get_user_by_email(current_user.email)
        target_user = user_crud.get_user_by_email(user_email)
        
        if not target_user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # SuperAdmin: no restrictions
        if "SuperAdmin" not in current_user_obj.get("roles", []):
            # Admin: must send to user in same organism
            if "Admin" in current_user_obj.get("roles", []):
                if target_user.get("organism_id") != current_user_obj.get("organism_id"):
                    raise HTTPException(
                        status_code=403,
                        detail="Can only send password reset to users in your organization"
                    )
            # Formateur: must send to user in same group
            elif "Formateur" in current_user_obj.get("roles", []):
                if target_user.get("group_id") != current_user_obj.get("group_id"):
                    raise HTTPException(
                        status_code=403,
                        detail="Can only send password reset to users in your group"
                    )
            else:
                raise HTTPException(status_code=403, detail="Not authorized to send password reset")
        
        logger.info(f"[USER MGMT] Permission granted to send password reset")
        
        # Send password reset email
        try:
            import json
            import requests
            from datetime import timedelta
            from app.auth.oauth2 import create_session_token
            import os
            
            mailgun_key = os.environ.get('MAILGUN_API_KEY')
            domain_name = "mail.ai-explorer.tech"
            
            if not mailgun_key:
                logger.error("[USER MGMT] MAILGUN_API_KEY not set")
                raise HTTPException(status_code=500, detail="Email service not configured")
            
            # Create a session token for password reset
            expires = timedelta(days=1)
            session_token = create_session_token(email=user_email, session_name="password_reset", expires_delta=expires)
            
            # Create password reset link
            reset_link = f"https://ai-explorer.tech/sign-up?session_token={session_token}"
            
            # Send email via Mailgun
            response = requests.post(
                f"https://api.eu.mailgun.net/v3/{domain_name}/messages",
                auth=("api", mailgun_key),
                data={
                    "from": f"Ai Explorer's team <postmaster@{domain_name}>",
                    "to": user_email,
                    "subject": "Réinitialiser votre mot de passe",
                    "template": "password_reset_template",
                    "h:X-Mailgun-Variables": json.dumps({
                        "reset_link": reset_link,
                        "email": user_email
                    })
                }
            )
            
            if response.status_code == 200:
                logger.info(f"[USER MGMT] Password reset email sent successfully to: {user_email}")
                return {
                    "success": True,
                    "message": f"Password reset email sent to {user_email}"
                }
            else:
                logger.error(f"[USER MGMT] Mailgun error: {response.text}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to send email: {response.text}"
                )
                
        except requests.exceptions.RequestException as e:
            logger.error(f"[USER MGMT] Request error: {str(e)}")
            # TODO: replace str(e) with generic message before prod
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error communicating with email service: {str(e)}"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[USER MGMT] Unexpected error: {str(e)}", exc_info=True)
        # TODO: replace str(e) with generic message before prod
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")
