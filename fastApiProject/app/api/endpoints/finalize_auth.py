import os

from app.core.audit import AuditAction, tracer_audit
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_AUTH
from app.services.auth_service import AuthService
from fastapi import APIRouter, Request, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.util import get_remote_address

router = APIRouter()
# Même configuration que login.py : désactivable via DISABLE_RATE_LIMIT (tests)
limiter = Limiter(
    key_func=get_remote_address,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
auth_service = AuthService()
logger = get_logger(__name__)


class FinalizeSignupRequest(BaseModel):
    token: str
    password: str


@router.post("/finalize-signup", status_code=status.HTTP_200_OK)
@limiter.limit(RATE_LIMIT_AUTH)  # endpoint sensible (pose un mot de passe) : même limite stricte que /auth/token
async def finaliser_inscription(request: Request, data: FinalizeSignupRequest):
    adresse_ip = request.client.host if request.client else "unknown"
    try:
        # Hachage bcrypt (environ 365 ms) dans le pool de threads, comme à la connexion
        return await run_in_threadpool(auth_service.finaliser_inscription, data.token, data.password)
    except Exception as e:
        # VOLONTAIRE : capture large pour garantir l'entrée du journal d'audit avant la relance ; le type et le détail de l'exception restent inchangés via un raise nu
        # L'utilisateur n'est pas identifié à ce stade, et ni le jeton ni le mot de passe ne sont journalisés
        tracer_audit(logger, AuditAction.USER_PASSWORD_SET, "inconnu", details={"ip": adresse_ip}, erreur=e)
        raise
