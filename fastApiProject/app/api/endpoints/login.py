import os
from datetime import timedelta

from app.api.dependencies import obtenir_utilisateur_courant
from app.auth.oauth2 import creer_token_acces
from app.core.audit import AuditAction, AuditResult, construire_trace_audit
from app.core.config import settings
from app.core.exceptions import AuthenticationException
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_AUTH, RATE_LIMIT_STANDARD
from app.core.security import empreinte_mot_de_passe
from app.models.token import Token
from app.models.users_model import UserDisplay
from app.services.auth_service import AuthService
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import OAuth2PasswordRequestForm
from slowapi import Limiter
from slowapi.util import get_remote_address

router = APIRouter()
limiter = Limiter(
    key_func=get_remote_address,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
logger = get_logger(__name__)
auth_service = AuthService()


@router.post("/token", response_model=Token)
@limiter.limit(RATE_LIMIT_AUTH)
async def login(request: Request, response: Response, form_data: OAuth2PasswordRequestForm = Depends()):

    """
    Authentifie l'utilisateur et définit le cookie HttpOnly. Le jeton est aussi renvoyé
    dans le corps de la réponse pour la compatibilité ascendante.
    Le front doit utiliser le cookie avec credentials: 'include'.
    """
    ip_address = request.client.host if request.client else "unknown"

    try:
        # bcrypt prend environ 365 ms : dans le pool de threads, il ne fige plus les autres requêtes
        user = await run_in_threadpool(auth_service.authentifier, form_data.username, form_data.password)
    except AuthenticationException as e:
        audit_msg = construire_trace_audit(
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
    # Le jeton est lié au mot de passe actuel : un changement de mot de passe invalide les sessions ouvertes
    access_token = creer_token_acces(
        data={"sub": user_email, "pwd": empreinte_mot_de_passe(user.hashed_password.get_secret_value())},
        expires_delta=access_token_expires,
    )

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Convertit les minutes en secondes
        expires=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        domain="",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
    )

    audit_msg = construire_trace_audit(
        action=AuditAction.USER_LOGIN,
        actor_email=user_email,
        org_id=getattr(user, "organism_id", None),
        details={"ip": ip_address},
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/logout")
@limiter.limit(RATE_LIMIT_STANDARD)
async def se_deconnecter(request: Request, response: Response, user: UserDisplay = Depends(obtenir_utilisateur_courant)):
    """
    Endpoint de déconnexion - efface le cookie d'authentification HttpOnly.

    Args:
        response (Response): Objet Response FastAPI pour effacer les cookies
        user (UserDisplay): Utilisateur actuellement authentifié (pour vérification)

    Returns:
        dict: Message de confirmation
    """
    audit_msg = construire_trace_audit(
        action=AuditAction.USER_LOGOUT,
        actor_email=user.email,
        org_id=user.organism_id,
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

    return {"message": "Déconnexion réussie", "status": "success"}


@router.get("/protected-route")
@limiter.limit(RATE_LIMIT_STANDARD)
async def route_protegee(request: Request, user: UserDisplay = Depends(obtenir_utilisateur_courant)):
    """Route protégée confirme que l'authentification fonctionne."""
    return {"message": "Bonjour, " + user.email}
