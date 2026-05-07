from fastapi import APIRouter, Security
from app.api.dependencies import get_current_user
from app.services.stats_service import StatsService

router = APIRouter()
stats_service = StatsService()


@router.get("/global-usage")
async def get_global_usage(current_user=Security(get_current_user)):
    return await stats_service.get_global_usage(current_user.email)


    return summary