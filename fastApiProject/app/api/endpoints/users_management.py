"""
User Management Endpoints - CRUD operations with role-based access control

SuperAdmin: Can CRUD any users
Admin: Can CRUD users from the same organism
Formateur: Can CRUD users from the same group (group is subdivision of organism)
Formé: No access
"""

from fastapi import APIRouter, HTTPException, status, Security
from app.api.dependencies import get_current_user
from app.services.user_service import UserService
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from typing import List

router = APIRouter()
user_service = UserService()


@router.get("/management/debug/count")
async def debug_user_count(current_user: UserDisplay = Security(get_current_user)):
    """Debug endpoint to check user count — SuperAdmin only"""
    from app.core.logger import get_logger
    logger = get_logger(__name__)

    if "SuperAdmin" not in (current_user.roles or []):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="SuperAdmin only")

    all_users = user_service.get_all_users()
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
    
    return user_service.get_accessible_users(current_user.email)


@router.post("/management/create", response_model=UserDisplay, status_code=status.HTTP_201_CREATED)
async def create_managed_user(
    user_data: UserCreate,
    current_user: UserDisplay = Security(get_current_user)
):
    """
    Create a new user with role-based permission validation.
    
    - SuperAdmin: Can create any user
    - Admin: Can only create users in their organization
    - Formateur: Can only create users in their group
    - Others: Forbidden
    
    If no password is provided, user is created with PENDING status and a password reset
    email is sent automatically.
    """
    from app.core.logger import get_logger
    logger = get_logger(__name__)
    
    try:
        logger.info(f"[USER MGMT CREATE] Starting user creation for: {user_data.email}")
        
        current_user_obj = user_service.crud.get_user_by_email(current_user.email)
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
        user_service.check_role_hierarchy(current_user_obj.get("roles", []), target_roles)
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
        new_user = user_service.crud.create_user(user_data)
        logger.info(f"[USER MGMT CREATE] User created successfully: {new_user.get('email') if isinstance(new_user, dict) else new_user.email}")
        
        # If no password was provided, send password reset email
        if not user_data.password:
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
        
        result = user_service._format_user(new_user) if isinstance(new_user, dict) else new_user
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
    
    current_user_obj = user_service.crud.get_user_by_email(current_user.email)
    target_user = user_service.crud.get_user_by_email(user_email)
    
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
    user_service.check_role_hierarchy(current_user_obj.get("roles", []), target_roles)
    
    return user_service.update_user(user_email, user_data)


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

    current_user_obj = user_service.crud.get_user_by_email(current_user.email)
    target_user = user_service.crud.get_user_by_email(user_email)
    
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Extra security: Explicitly prevent non-SuperAdmin from deleting SuperAdmin users
    if "SuperAdmin" in target_user.get("roles", []) and "SuperAdmin" not in current_user_obj.get("roles", []):
        logger.warning(f"[USER MGMT DELETE] Attempted to delete SuperAdmin by {current_user.email} with role {current_user_obj.get('roles')}")
        raise HTTPException(status_code=403, detail="Not authorized to delete SuperAdmin users")
    
    # Check role hierarchy: user can only delete users at same level or below
    target_roles = target_user.get("roles", ["Formé"])
    user_service.check_role_hierarchy(current_user_obj.get("roles", []), target_roles)
    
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
    success = user_service.delete_user(str(target_user.get("_id")))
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
    
    current_user_obj = user_service.crud.get_user_by_email(current_user.email)
    target_user_obj = user_service.crud.get_user_by_email(user_email)
    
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
    
    return user_service._format_user(target_user_obj)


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
        
        current_user_obj = user_service.crud.get_user_by_email(current_user.email)
        target_user = user_service.crud.get_user_by_email(user_email)
        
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
