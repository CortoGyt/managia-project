from fastapi import APIRouter
from pydantic import BaseModel
from fastApiProject.app.services.auth_service import AuthService

router = APIRouter()
auth_service = AuthService()


class FinalizeSignupRequest(BaseModel):
    token: str
    password: str


@router.post("/finalize-signup")
async def finalize_signup(data: FinalizeSignupRequest):
    return auth_service.finalize_signup(data.token, data.password)


    return {"success": True, "message": "Votre compte a été configuré et activé avec succès !"}
