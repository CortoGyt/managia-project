from fastapi import APIRouter, UploadFile, File, Body, Request, Security
from typing import List
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastApiProject.app.core.rate_limit import RATE_LIMIT_DATA_OPS
from fastApiProject.app.api.dependencies import get_current_user
from fastApiProject.app.services.csv_service import CsvService

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
csv_service = CsvService()


@router.post("/process")
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def process_csv_for_preview(request: Request, file: UploadFile = File(...), current_user=Security(get_current_user)):
    content = await file.read()
    return csv_service.process_preview(file.filename, content)


@router.post("/confirm")
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def confirm_csv_import(request: Request, data: List[dict] = Body(...), current_user=Security(get_current_user)):
    return csv_service.confirm_import(data)
