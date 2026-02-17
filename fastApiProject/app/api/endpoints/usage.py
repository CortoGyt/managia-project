from fastapi import APIRouter, Security
from app.api.dependencies import get_current_user
from app.models.usage_model import UserGlobalUsage
from app.crud.usage_crud import UsageCRUD

router = APIRouter()
usage_crud = UsageCRUD()

@router.get("/my-usage", response_model=UserGlobalUsage)
async def get_my_usage(current_user = Security(get_current_user)):
    return await usage_crud.get_all_user_usage(current_user.email)