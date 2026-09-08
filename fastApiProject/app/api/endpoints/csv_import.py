import os
from fastapi import APIRouter, UploadFile, File, Body, Request, Security, HTTPException
from typing import List, Union
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.rate_limit import RATE_LIMIT_DATA_OPS
from app.api.dependencies import get_current_user, require_roles
from app.core.logger import get_logger
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.services.csv_service import CsvService
from app.models.csv_models import CSVImportResponse, CSVPreviewResponse, CSVPreviewResponseWithValidation, CSVRowData
from app.core.exceptions import ValidationException, InvalidFileException

router = APIRouter()
limiter = Limiter(
    key_func=get_remote_address,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
csv_service = CsvService()
logger = get_logger(__name__)


@router.post("/process", response_model=CSVPreviewResponseWithValidation)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def process_csv_for_preview(request: Request, file: UploadFile = File(...), current_user=Security(get_current_user)):
    """
    Process CSV for preview.

    Validates that all formateurs exist in the database.
    If any formateurs are missing, returns validation report (success=false) with details.
    User must fix the CSV or add missing formateurs, then re-upload.
    """
    try:
        content = await file.read()
        result = csv_service.process_preview(file.filename, content)

        # Log formateur validation failures for audit trail
        if not result.get("success"):
            validation_report = result.get("formateurs_validation")
            if validation_report:
                audit_msg = build_audit_log(
                    action=AuditAction.CSV_IMPORT_PROCESS,
                    actor_email=current_user.email,
                    details={
                        "status": "formateur_validation_failed",
                        "missing_formateurs": validation_report.total_missing_formateurs,
                        "affected_eleves": validation_report.total_affected_eleves,
                        "affected_groups": validation_report.total_affected_groups,
                    },
                    result=AuditResult.PARTIAL,
                )
                logger.info(audit_msg)
        else:
            audit_msg = build_audit_log(
                action=AuditAction.CSV_IMPORT_PROCESS,
                actor_email=current_user.email,
                details={"rows_parsed": result.get("count")},
                result=AuditResult.SUCCESS,
            )
            logger.info(audit_msg)

        return result
    except InvalidFileException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/confirm", response_model=CSVImportResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def confirm_csv_import(request: Request, data: List[CSVRowData] = Body(...), current_user=Security(require_roles("SuperAdmin", "Admin"))):
    try:
        result = csv_service.confirm_import(data, current_user)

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
