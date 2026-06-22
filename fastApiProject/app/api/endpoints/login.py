from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from slowapi import Limiter
from slowapi.util import get_remote_address

from fastApiProject.app.auth.oauth2 import create_access_token
from fastApiProject.app.api.dependencies import get_current_user
from fastApiProject.app.core.config import settings
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.rate_limit import RATE_LIMIT_AUTH, RATE_LIMIT_STANDARD
from fastApiProject.app.core.exceptions import AuthenticationException
from fastApiProject.app.core.audit import AuditAction, AuditResult, build_audit_log
from fastApiProject.app.models.token import Token
from fastApiProject.app.models.users_model import UserDisplay
from fastApiProject.app.services.auth_service import AuthService

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
logger = get_logger(__name__)
auth_service = AuthService()


@router.post("/token", response_model=Token)
@limiter.limit(RATE_LIMIT_AUTH)
async def login(request: Request, response: Response, form_data: OAuth2PasswordRequestForm = Depends()):

    """
    Authenticate user and set HttpOnly cookie. Token also returned in body for backward compatibility.
    Frontend should use cookie with credentials: 'include'.
    """
    ip_address = request.client.host if request.client else "unknown"

    try:
        user = auth_service.authenticate(form_data.username, form_data.password)
    except AuthenticationException as e:
        audit_msg = build_audit_log(
            action=AuditAction.USER_LOGIN_FAILED,
            actor_email=form_data.username,
            details={"ip": ip_address},
            result=AuditResult.FAILURE,
            error_reason=str(e.message)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e.message))

    user_email = user.email if hasattr(user, "email") else user.get("email")

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": user_email}, expires_delta=access_token_expires)

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Convert minutes to seconds
        expires=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        domain="",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
    )

    audit_msg = build_audit_log(
        action=AuditAction.USER_LOGIN,
        actor_email=user_email,
        details={"ip": ip_address},
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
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
    audit_msg = build_audit_log(
        action=AuditAction.USER_LOGOUT,
        actor_email=user.email,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)

    response.delete_cookie(
        key="access_token",
        path="/",
        domain="",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
    )

    return {"message": "Logged out successfully", "status": "success"}


@router.get("/protected-route")
@limiter.limit(RATE_LIMIT_STANDARD)
async def protected_route(request: Request, user: UserDisplay = Depends(get_current_user)):
    """Protected route — confirms authentication is working."""
    return {"message": "Hello, " + user.email}
