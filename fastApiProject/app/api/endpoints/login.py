from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.auth.oauth2 import create_access_token
from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_AUTH, RATE_LIMIT_STANDARD
from app.core.exceptions import AuthenticationException, AuthorizationException
from app.core.error_handler import log_security_event
from app.crud.users_crud import UserCRUD
from app.models.token import Token
from app.models.users_model import UserDisplay

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
logger = get_logger(__name__)


@router.post("/token", response_model=Token)
@limiter.limit(RATE_LIMIT_AUTH)
async def login(request: Request, response: Response, form_data: OAuth2PasswordRequestForm = Depends()):

    """
    Authentification de l'utilisateur et génération d'un token.
    
    ✓ NOTE: Token is returned BOTH in response body (for backward compatibility)
    AND in HttpOnly cookie (for security).
    Clients should preferably use the cookie via credentials: 'include'.

    Args:
        response (Response): FastAPI Response object to set cookies
        form_data (OAuth2PasswordRequestForm): Le formulaire de demande de mot de passe OAuth2 contenant le nom d'utilisateur et le mot de passe.

    Returns:
        Token: Génération du token si l'authentification est réussie.

    Raises:
        HTTPException: Si le nom d'utilisateur ou le mot de passe est incorrect, une erreur 401 Unauthorized est levée.
    """
    user_crud = UserCRUD()
    user = user_crud.authenticate_user(form_data.username, form_data.password)
    
    if not user:
        log_security_event("failed_login", form_data.username, reason="invalid_credentials")
        raise AuthenticationException(
            message="Invalid email or password",
            log_details=f"Failed login for user: {form_data.username}"
        )

    # 2. Vérification sécurisée (marche pour Dict et Objet)
    is_conf = user.is_configured if hasattr(user, "is_configured") else user.get("is_configured", False)
    is_act = user.is_active if hasattr(user, "is_active") else user.get("is_active", True)
    user_email = user.email if hasattr(user, "email") else user.get("email")

    if not is_conf:
        log_security_event("login_blocked", user_email, reason="account_not_configured")
        raise AuthenticationException(
            message="Your account setup is not complete. Please check your email.",
            log_details=f"Login blocked for unconfigured account: {user_email}"
        )

    if not is_act:
        log_security_event("login_blocked", user_email, reason="account_disabled")
        raise AuthorizationException(
            message="Your account has been disabled.",
            log_details=f"Login blocked for disabled account: {user_email}"
        )
        
    # GENERATION DU TOKEN
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    # Utilisation de user_email qu'on a extrait proprement plus haut
    access_token = create_access_token(data={"sub": user_email}, expires_delta=access_token_expires)
    
    # ✓ SET HTTPONLY COOKIE (secure, tamper-proof)
    # This should be used by frontend with credentials: 'include'
    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Convert minutes to seconds
        expires=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        domain=None,  # Can be restricted to specific domain in production
        secure=True,  # Only send over HTTPS (should be True in production)
        httponly=True,  # Prevent JavaScript access (XSS protection)
        samesite="none",  # Required for cross-origin cookie (frontend/backend on different domains)
    )
    
    logger.info(f"User {user_email} logged in successfully")
    
    # Return token in body for backward compatibility
    # (but frontend should use the cookie instead)
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/logout")
@limiter.limit(RATE_LIMIT_STANDARD)
async def logout(request: Request, response: Response, user: UserDisplay = Depends(get_current_user)):
    """
    Logout endpoint - clears the HttpOnly authentication cookie.
    
    Args:
        response (Response): FastAPI Response object to clear cookies
        user (UserDisplay): Current authenticated user (for verification)
    
    Returns:
        dict: Confirmation message
    """
    logger.info(f"User {user.email} logged out")
    
    # ✓ DELETE HTTPONLY COOKIE
    response.delete_cookie(
        key="access_token",
        path="/",
        domain=None,
        secure=True,
        httponly=True,
        samesite="lax"
    )
    
    return {"message": "Logged out successfully", "status": "success"}


@router.get("/protected-route")
@limiter.limit(RATE_LIMIT_STANDARD)
async def protected_route(request: Request, user: UserDisplay = Depends(get_current_user)):
    """
    Une route protégée qui renvoie un message de salutation à l'utilisateur authentifié.

    Args:
        user (UserDisplay): L'utilisateur actuellement authentifié obtenu via le token JWT.

    Returns:
        dict: Un dictionnaire contenant un message de salutation à l'utilisateur authentifié.
    """
    return {"message": "Hello, " + user.email}
