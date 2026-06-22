from fastapi import APIRouter, UploadFile, File, Body, Request, Security, HTTPException
from typing import List
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastApiProject.app.core.rate_limit import RATE_LIMIT_DATA_OPS
from fastApiProject.app.api.dependencies import get_current_user
from fastApiProject.app.services.csv_service import CsvService
from fastApiProject.app.models.csv_models import CSVImportResponse, CSVPreviewResponse
from fastApiProject.app.core.exceptions import ValidationException

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
csv_service = CsvService()


@router.post("/process", response_model=CSVPreviewResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def process_csv_for_preview(request: Request, file: UploadFile = File(...), current_user=Security(get_current_user)):
    try:
        content = await file.read()
        return csv_service.process_preview(file.filename, content)
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/confirm", response_model=CSVImportResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def confirm_csv_import(request: Request, data: List[dict] = Body(...), current_user=Security(get_current_user)):
    try:
        return csv_service.confirm_import(data)
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))
