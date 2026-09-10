from app.services.auth_service import AuthService
from fastapi import APIRouter, status
from pydantic import BaseModel

router = APIRouter()
auth_service = AuthService()


class FinalizeSignupRequest(BaseModel):
    token: str
    password: str


@router.post("/finalize-signup", status_code=status.HTTP_200_OK)
async def finalize_signup(data: FinalizeSignupRequest):
    return auth_service.finalize_signup(data.token, data.password)
