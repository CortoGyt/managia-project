import os

from app.core.rate_limit import RATE_LIMIT_AUTH
from app.services.auth_service import AuthService
from fastapi import APIRouter, Request, status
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


class FinalizeSignupRequest(BaseModel):
    token: str
    password: str


@router.post("/finalize-signup", status_code=status.HTTP_200_OK)
@limiter.limit(RATE_LIMIT_AUTH)  # endpoint sensible (pose un mot de passe) : même limite stricte que /auth/token
async def finalize_signup(request: Request, data: FinalizeSignupRequest):
    return auth_service.finalize_signup(data.token, data.password)
