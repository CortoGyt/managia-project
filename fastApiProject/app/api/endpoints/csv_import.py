from fastapi import APIRouter, UploadFile, File, Body, Request, Security, HTTPException
from typing import List
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastApiProject.app.core.rate_limit import RATE_LIMIT_DATA_OPS
from fastApiProject.app.api.dependencies import get_current_user
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.audit import AuditAction, AuditResult, build_audit_log
from fastApiProject.app.services.csv_service import CsvService
from fastApiProject.app.models.csv_models import CSVImportResponse, CSVPreviewResponse
from fastApiProject.app.core.exceptions import ValidationException, InvalidFileException

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
csv_service = CsvService()
logger = get_logger(__name__)


@router.post("/process", response_model=CSVPreviewResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def process_csv_for_preview(request: Request, file: UploadFile = File(...), current_user=Security(get_current_user)):
    try:
        content = await file.read()
        return csv_service.process_preview(file.filename, content)
    except InvalidFileException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/confirm", response_model=CSVImportResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def confirm_csv_import(request: Request, data: List[dict] = Body(...), current_user=Security(get_current_user)):
    try:
        result = csv_service.confirm_import(data)

        # Audit log for CSV import confirmation (result is dict from service)
        errors_list = result.get("errors", []) if isinstance(result, dict) else result.errors
        result_status = AuditResult.SUCCESS if len(errors_list) == 0 else AuditResult.PARTIAL

        users_created = result["users"] if isinstance(result, dict) else result.users
        groups_created = result["groups"] if isinstance(result, dict) else result.groups
        emails_sent = result["emails_sent"] if isinstance(result, dict) else result.emails_sent

        audit_msg = build_audit_log(
            action=AuditAction.CSV_IMPORT_CONFIRM,
            actor_email=current_user.email,
            details={
                "users_created": users_created,
                "groups_created": groups_created,
                "errors_count": len(errors_list),
                "emails_sent": emails_sent
            },
            result=result_status
        )
        logger.info(audit_msg)
        return result
    except ValidationException as e:
        audit_msg = build_audit_log(
            action=AuditAction.CSV_IMPORT_CONFIRM,
            actor_email=current_user.email,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=400, detail=str(e))
