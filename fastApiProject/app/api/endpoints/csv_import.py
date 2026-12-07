import os

from app.api.dependencies import exiger_roles
from app.core.audit import AuditAction, AuditResult, construire_trace_audit
from app.core.constants import MAX_FILE_SIZE_BYTES
from app.core.exceptions import InvalidFileException, ValidationException
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_DATA_OPS
from app.models.csv_models import (
    CSVImportResponse,
    CSVPreviewResponseWithValidation,
    CSVRowData,
)
from app.services.csv_service import CsvService
from fastapi import APIRouter, Body, File, HTTPException, Request, Security, UploadFile
from slowapi import Limiter
from slowapi.util import get_remote_address

router = APIRouter()
limiter = Limiter(
    key_func=get_remote_address,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
csv_service = CsvService()
logger = get_logger(__name__)


@router.post("/process", response_model=CSVPreviewResponseWithValidation)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def traiter_csv_pour_apercu(request: Request, file: UploadFile = File(...), current_user=Security(exiger_roles("SuperAdmin", "Admin"))):
    """
    Traite le CSV pour l'aperçu.

    Réservé à SuperAdmin et Admin, comme /confirm : le rapport de validation révèle quels formateurs
    existent dans l'organisme de l'appelant.

    Vérifie que tous les formateurs existent en base.
    Si des formateurs sont manquants, renvoie le rapport de validation (success=false) avec les détails.
    L'utilisateur doit corriger le CSV ou ajouter les formateurs manquants, puis retéléverser.
    """
    try:
        # Lecture bornée : au plus un octet de plus que la limite. Le service refuse alors le fichier (400) sans
        # qu'un envoi de plusieurs dizaines de Mo soit chargé en mémoire.
        content = await file.read(MAX_FILE_SIZE_BYTES + 1)
        result = csv_service.traiter_apercu(file.filename, content, current_user)

        # Journalise les échecs de validation des formateurs pour l'audit
        if not result.get("success"):
            validation_report = result.get("formateurs_validation")
            if validation_report:
                audit_msg = construire_trace_audit(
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
            audit_msg = construire_trace_audit(
                action=AuditAction.CSV_IMPORT_PROCESS,
                actor_email=current_user.email,
                details={"rows_parsed": result.get("count")},
                result=AuditResult.SUCCESS,
            )
            logger.info(audit_msg)

        return result
    # e.message : message destiné à l'utilisateur ; str(e) donnerait le texte de journal (log_details)
    except InvalidFileException as e:
        raise HTTPException(status_code=400, detail=e.message)
    except ValidationException as e:
        raise HTTPException(status_code=400, detail=e.message)


@router.post("/confirm", response_model=CSVImportResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def confirmer_import_csv(request: Request, data: list[CSVRowData] = Body(...), current_user=Security(exiger_roles("SuperAdmin", "Admin"))):
    try:
        result = csv_service.confirmer_import(data, current_user)

        # Journal d'audit pour la confirmation de l'import CSV (result est un dict venant du service)
        errors_list = result.get("errors", []) if isinstance(result, dict) else result.errors
        result_status = AuditResult.SUCCESS if len(errors_list) == 0 else AuditResult.PARTIAL

        users_created = result["users"] if isinstance(result, dict) else result.users
        groups_created = result["groups"] if isinstance(result, dict) else result.groups
        emails_sent = result["emails_sent"] if isinstance(result, dict) else result.emails_sent

        audit_msg = construire_trace_audit(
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
        audit_msg = construire_trace_audit(
            action=AuditAction.CSV_IMPORT_CONFIRM,
            actor_email=current_user.email,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=400, detail=e.message)
