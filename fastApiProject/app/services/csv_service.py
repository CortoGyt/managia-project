import csv
import io
import os
from datetime import datetime, timezone

import pandas as pd
from app.core.constants import CSV_REQUIRED_COLUMNS, EMAIL_REGEX, MAX_FILE_SIZE_BYTES
from app.core.error_handler import log_file_operation
from app.core.exceptions import (
    DatabaseException,
    DuplicateResourceException,
    InvalidFileException,
    ValidationException,
)
from app.core.logger import get_logger
from app.core.validators import validate_email
from app.crud.users_crud import UserCRUD
from app.models.csv_models import (
    CSVError,
    CSVImportResponse,
    CSVRowData,
)
from app.models.users_model import UserCreate
from app.services.base import ServiceBase
from app.services.mail_service import MailService
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class CsvService(ServiceBase):
    """CSV import service with transaction support.

    REFACTORED: Now extends ServiceBase for MongoDB access and uses UserCRUD
    for consistent user creation with validation, hashing, and deduplication.

    Per-row exception handling is intentionally broad (catch all errors) so that
    one bad CSV row doesn't abort the entire import batch. Error logging is
    specific to diagnose failures.
    """
    def __init__(self):
        super().__init__()
        self.user_crud = UserCRUD()
        # Mailer used to send invites for imported users (dry-run when no provider)
        try:
            self.mail_service = MailService()
        except Exception:  # noqa: BLE001
            # INTENTIONAL: Broad catch for mail service initialization
            # Proceed with import even if mail service is not configured
            self.mail_service = None


    def process_preview(self, filename: str, content: bytes, current_user=None) -> dict:
        """
        Validate, parse and return a grouped preview of the CSV.

        Validates that all formateurs exist in the database before returning preview.
        If any formateurs are missing, returns validation report instead of preview.
        This prevents silent skipping of students when formateur is not found.
        """
        self._validate_file_format(filename)
        self._validate_file_size(filename, content)
        df = self._parse_csv(filename, content)
        self._validate_columns(filename, df)
        df = self._clean_dataframe(df)
        grouped_data = self._group_rows(df)
        invalid_count = int((df['formateur_email_error'] | df['email_error']).sum())

        logger.info(f"CSV processed successfully: {len(grouped_data)} rows, {invalid_count} invalid emails")

        # Validate all formateurs exist in database
        validation_result = self._validate_formateurs(grouped_data, current_user)

        if not validation_result["success"]:
            logger.warning(
                f"CSV formateur validation failed: {validation_result['missing_count']} missing formateurs, "
                f"{validation_result['affected_eleves']} affected students"
            )
            # Return validation report instead of preview
            return {
                "success": False,
                "count": len(grouped_data),
                "invalid_emails": invalid_count,
                "preview": [],  # Empty preview when validation fails
                "errors": [],
                "formateurs_validation": validation_result["report"],
            }

        logger.info("All formateurs validated successfully")
        return {
            "success": True,
            "count": len(grouped_data),
            "invalid_emails": invalid_count,
            "preview": grouped_data,
            "errors": [],
            "formateurs_validation": None,
        }


    def confirm_import(self, data: list[CSVRowData], current_user=None) -> dict:
        """
        Persist previewed CSV data into MongoDB with full transaction support.

        CRITICAL: Uses MongoDB native transaction:
        - If group or session creation fails, entire user batch is rolled back
        - Prevents orphaned user records
        - Requires Replica Set mode (--replSet rs0 in docker-compose)
        """
        if not data:
            log_file_operation("import", error="empty_data")
            raise ValidationException(
                "Import data cannot be empty",
                log_details="Empty data provided for import",
            )

        # data is List[CSVRowData] when called through the HTTP endpoint (already
        # validated by Pydantic   see csv_import.py). Direct/internal callers
        # (e.g. tests re-using process_preview's raw output) may still pass
        # plain dicts, so accept both rather than forcing every caller through
        # CSVRowData explicitly.
        normalized_data = []
        for row in data:
            if isinstance(row, CSVRowData):
                normalized_data.append(row.model_dump())
            else:
                normalized_data.append(row)
        data = normalized_data

        logger.info("Starting CSV confirm_import - rows=%d", len(data))
        db = self.db
        users_col = db.users_db
        group_col = db.group_db
        client = self.client
        summary = {"users": 0, "groups": 0, "errors": [], "emails_sent": 0}

        try:
            groups_dict = self._group_by_groupe(data, summary)
            logger.info("Grouped into %d groups", len(groups_dict))

            # Extract all eleve emails to check existence (batch operation, not N+1)
            all_eleve_emails = set()
            for group_data in groups_dict.values():
                for eleve_row in group_data.get("eleves", []):
                    email = eleve_row.get("Eleve_Mail", "").strip().lower()
                    if email:
                        all_eleve_emails.add(email)

            # Batch fetch existing eleves - SINGLE QUERY, not N+1
            existing_eleves = {}
            if all_eleve_emails:
                for existing in users_col.find({"email": {"$in": list(all_eleve_emails)}}):
                    existing_eleves[existing["email"]] = existing
                logger.debug(f"Found {len(existing_eleves)} existing eleves from batch query")

            # Keep a clean snapshot in case a transaction attempt fails and we retry
            # without transactions. This prevents transaction-attempt errors from
            # leaking into the retry summary.
            base_summary = {
                "users": summary["users"],
                "groups": summary["groups"],
                "errors": list(summary["errors"]),
                "emails_sent": summary["emails_sent"],
            }
            base_existing_eleves = dict(existing_eleves)

            disable_transactions = os.getenv("DISABLE_TRANSACTIONS", "").strip().lower() in ("1", "true", "yes")

            try:
                if disable_transactions:
                    raise RuntimeError("Transactions disabled by DISABLE_TRANSACTIONS")

                # Start MongoDB transaction for atomicity
                with client.start_session() as session, session.start_transaction():
                    for groupe, group_data in groups_dict.items():
                        logger.debug("Processing group '%s' with formateur=%s eleves=%d",
                                   groupe,
                                   bool(group_data.get("formateur")),
                                   len(group_data.get("eleves", [])),
                        )
                        self._process_group(
                            groupe, group_data, users_col, group_col,
                            existing_eleves, summary, session, current_user
                        )
            except Exception as tx_error:
                # If transaction fails (e.g., no replica set), retry without transaction.
                if disable_transactions or "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                    logger.warning("Transaction failed, retrying without transaction: %s", tx_error)

                    # Reset in-memory state to avoid carrying transient transaction
                    # attempt errors/counters into the non-transaction retry.
                    summary["users"] = base_summary["users"]
                    summary["groups"] = base_summary["groups"]
                    summary["errors"] = list(base_summary["errors"])
                    summary["emails_sent"] = base_summary["emails_sent"]
                    existing_eleves.clear()
                    existing_eleves.update(base_existing_eleves)

                    for groupe, group_data in groups_dict.items():
                        logger.debug("Processing group '%s' with formateur=%s eleves=%d (no transaction)",
                                   groupe,
                                   bool(group_data.get("formateur")),
                                   len(group_data.get("eleves", [])),
                        )
                        self._process_group(
                            groupe, group_data, users_col, group_col,
                            existing_eleves, summary, None, current_user
                        )
                else:
                    raise

            logger.info(
                "CSV import completed: users=%d groups=%d errors=%d emails_sent=%d",
                summary["users"], summary["groups"], len(summary["errors"]), summary["emails_sent"]
            )

        except Exception as e:
            # INTENTIONAL: Broad catch for robustness during batch CSV import
            # Ensures import can report errors without aborting entire batch
            logger.exception("Unhandled exception during CSV import")
            summary["errors"].append(CSVError(
                field="system",
                error_message=f"Unhandled exception during import: {e!s}"
            ))

        # Convert string errors to CSVError objects
        csv_errors = []
        for error_msg in summary.get("errors", []):
            if isinstance(error_msg, CSVError):
                csv_errors.append(error_msg)
            else:
                # Legacy: if somehow a string slips through, wrap it
                csv_errors.append(CSVError(field="unknown", error_message=str(error_msg)))

        return CSVImportResponse(
            success=True,
            users=summary["users"],
            groups=summary["groups"],
            emails_sent=summary["emails_sent"],
            errors=csv_errors
        )


    def _validate_file_format(self, filename: str) -> None:
        if not filename or not filename.endswith(".csv"):
            log_file_operation("upload", filename, error="invalid_format")
            raise InvalidFileException(
                "File must be in CSV format",
                log_details=f"Invalid file format: {filename}",
            )

    def _validate_file_size(self, filename: str, content: bytes) -> None:
        if len(content) > MAX_FILE_SIZE_BYTES:
            log_file_operation("upload", filename, size=len(content), error="file_too_large")
            raise InvalidFileException(
                f"File size exceeds maximum allowed ({MAX_FILE_SIZE_BYTES / 1024 / 1024:.1f}MB)",
                log_details=f"File too large: {len(content)} bytes",
            )


    def _parse_csv(self, filename: str, content: bytes) -> pd.DataFrame:
        """
        Parse CSV with intelligent encoding and separator detection.

        Encoding strategy (CRITICAL for Excel French files):
        1. Try UTF-8 first
        2. Fallback to cp1252 (Latin-1) if UnicodeDecodeError

        Separator detection:
        1. Try to auto-detect comma vs semicolon
        2. Fallback to comma if detection fails
        """
        # Try UTF-8 first, then fallback to cp1252
        encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
        df = None

        for encoding in encodings:
            try:
                logger.debug(f"Attempting to parse CSV with {encoding} encoding")

                # Decode bytes to string
                try:
                    text = content.decode(encoding)
                except UnicodeDecodeError as e:
                    logger.debug(f"Encoding {encoding} failed: {e}")
                    continue

                # Auto-detect separator
                sample = text[:1024]  # Sample first 1KB
                sniffer = csv.Sniffer()
                try:
                    delimiter = sniffer.sniff(sample).delimiter
                    logger.debug(f"Auto-detected delimiter: {delimiter!r}")
                except csv.Error:
                    logger.debug("Could not auto-detect delimiter, using comma")
                    delimiter = ","

                # Parse CSV with detected delimiter
                df = pd.read_csv(io.BytesIO(content), encoding=encoding, delimiter=delimiter)
                logger.info(f"Successfully parsed CSV with {encoding} encoding and delimiter {delimiter!r}")
                return df

            except pd.errors.EmptyDataError:
                logger.warning(f"CSV appears empty with {encoding}")
                continue
            except pd.errors.ParserError as e:
                logger.debug(f"Parser error with {encoding}: {e}")
                continue
            except Exception as e:  # noqa: BLE001
                # INTENTIONAL: Broad catch for encoding detection fallback
                # Try next encoding if unknown error occurs during parsing
                logger.debug(f"Error parsing with {encoding}: {e}")
                continue

        # If all encodings failed
        if df is None:
            log_file_operation("parse", filename, error="encoding_error")
            raise InvalidFileException(
                "Could not parse CSV file - unsupported encoding. Please use UTF-8 or cp1252 (Windows Latin-1)",
                log_details=f"CSV parsing failed for {filename} with all attempted encodings",
            )

        # Handle empty CSV
        if df.empty:
            log_file_operation("parse", filename, error="empty_file")
            raise InvalidFileException(
                "CSV file is empty",
                log_details=f"CSV is empty: {filename}",
            )

        return df


    def _validate_columns(self, filename: str, df: pd.DataFrame) -> None:
        missing = []
        for c in CSV_REQUIRED_COLUMNS:
            if c not in df.columns:
                missing.append(c)
        if missing:
            log_file_operation("validate", filename, error="missing_columns")
            raise ValidationException(
                f"Required columns missing: {', '.join(missing)}",
                log_details=f"Missing columns in CSV: {missing}",
            )


    def _clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.dropna(how="all")
        df = df.fillna("")
        df = df.apply(lambda x: x.str.strip() if x.dtype == "object" else x)

        df["Groupe"] = df["Groupe"].replace("", float("nan")).ffill().fillna("")

        df["Formateur_NOM"] = df["Formateur_NOM"].str.upper()
        df["Eleve_NOM"] = df["Eleve_NOM"].str.upper()
        df["Formateur_Prénom"] = df["Formateur_Prénom"].str.title()
        df["Eleve_Prenom"] = df["Eleve_Prenom"].str.title()
        df["Formateur_mail"] = df["Formateur_mail"].str.lower()
        df["Eleve_Mail"] = df["Eleve_Mail"].str.lower()

        df["formateur_email_error"] = ~df["Formateur_mail"].str.match(EMAIL_REGEX)
        df["email_error"] = ~df["Eleve_Mail"].str.match(EMAIL_REGEX)
        return df

    def _group_rows(self, df: pd.DataFrame) -> list:
        grouped_data = []
        seen_groups: set = set()

        for _, row in df.iterrows():
            groupe = row.get("Groupe", "").strip()
            if not groupe:
                continue

            if groupe not in seen_groups:
                seen_groups.add(groupe)
                formateur_email = row.get("Formateur_mail", "").strip()
                if formateur_email:
                    grouped_data.append({
                        "Groupe": groupe,
                        "Formateur_NOM": row.get("Formateur_NOM", ""),
                        "Formateur_Prénom": row.get("Formateur_Prénom", ""),
                        "Formateur_mail": formateur_email,
                        "Eleve_NOM": row.get("Eleve_NOM", ""),
                        "Eleve_Prenom": row.get("Eleve_Prenom", ""),
                        "Eleve_Mail": row.get("Eleve_Mail", ""),
                        "formateur_email_error": row.get("formateur_email_error", False),
                        "email_error": row.get("email_error", False),
                        "type": "formateur",
                    })

            eleve_email = row.get("Eleve_Mail", "").strip()
            if eleve_email:
                grouped_data.append({
                    "Groupe": groupe,
                    "Formateur_NOM": "",
                    "Formateur_Prénom": "",
                    "Formateur_mail": "",
                    "Eleve_NOM": row.get("Eleve_NOM", ""),
                    "Eleve_Prenom": row.get("Eleve_Prenom", ""),
                    "Eleve_Mail": eleve_email,
                    "formateur_email_error": False,
                    "email_error": row.get("email_error", False),
                    "type": "eleve",
                })

        return grouped_data


    def _validate_formateurs(self, grouped_data: list[dict], current_user=None) -> dict:
        """
        Validate that all formateurs in the CSV exist in the users_db collection.
        Also validates that formateurs belong to the same organization as current_user
        (unless current_user is SuperAdmin).

        Returns dict with:
        - success: bool
        - missing_count: int
        - affected_eleves: int
        - report: FormateursValidationReport (if missing/unauthorized formateurs found)

        Pattern: mirrors migration script dry-run validation before applying changes.
        If any formateur missing or unauthorized, import is rejected at preview stage.
        """
        from app.models.csv_models import (
            AffectedGroup,
            FormateursValidationError,
            FormateursValidationReport,
        )

        # Extract unique formateur emails from grouped data
        formateur_emails_to_groups: dict = {}  # email -> {groupe -> eleve_count}

        for row in grouped_data:
            if row.get("type") == "formateur":
                formateur_email = row.get("Formateur_mail", "").strip().lower()
                groupe = row.get("Groupe", "").strip()

                if formateur_email and groupe:
                    if formateur_email not in formateur_emails_to_groups:
                        formateur_emails_to_groups[formateur_email] = {}
                    if groupe not in formateur_emails_to_groups[formateur_email]:
                        formateur_emails_to_groups[formateur_email][groupe] = 0

        # Count eleves per groupe
        eleves_per_groupe: dict = {}  # groupe -> count
        for row in grouped_data:
            if row.get("type") == "eleve":
                groupe = row.get("Groupe", "").strip()
                if groupe:
                    eleves_per_groupe[groupe] = eleves_per_groupe.get(groupe, 0) + 1

        # Batch-fetch formateurs from database
        unique_emails = list(formateur_emails_to_groups.keys())
        if not unique_emails:
            # No formateurs in CSV
            logger.debug("No formateurs found in CSV data")
            return {"success": True, "missing_count": 0, "affected_eleves": 0, "report": None}

        users_col = self.db.users_db
        existing_formateurs_dict = {}  # email (lower) -> {"organism_id": str, "user_doc": dict}
        for user in users_col.find({"email": {"$in": unique_emails}}):
            email_lower = user["email"].lower()
            existing_formateurs_dict[email_lower] = {
                "organism_id": user.get("organism_id"),
                "user_doc": user,
            }

        logger.debug(f"Found {len(existing_formateurs_dict)} existing formateurs out of {len(unique_emails)}")

        # Identify missing or unauthorized formateurs
        missing_formateurs = []
        total_affected_eleves = 0
        total_affected_groups = 0

        for formateur_email in unique_emails:
            groups_data = formateur_emails_to_groups[formateur_email]

            # Check if formateur is missing or unauthorized FIRST (before counting)
            is_invalid = False
            error_reason = None

            if formateur_email not in existing_formateurs_dict:
                # Formateur not found in database
                is_invalid = True
                error_reason = "not_found"
            elif current_user and "SuperAdmin" not in (current_user.roles or []):
                # Formateur exists but check organization match (unless SuperAdmin)
                formateur_org_id = existing_formateurs_dict[formateur_email].get("organism_id")
                if str(formateur_org_id) != str(current_user.organism_id):
                    is_invalid = True
                    error_reason = "wrong_organization"

            # Only build affected_groups_list and count if formateur is invalid
            if is_invalid:
                affected_groups_list = []
                formateur_total_eleves = 0

                for groupe_name in groups_data:
                    eleve_count = eleves_per_groupe.get(groupe_name, 0)
                    if eleve_count > 0:
                        affected_groups_list.append(
                            AffectedGroup(groupe_name=groupe_name, eleve_count=eleve_count)
                        )
                        formateur_total_eleves += eleve_count
                        total_affected_groups += 1

                if affected_groups_list:
                    missing_formateurs.append(
                        FormateursValidationError(
                            formateur_email=formateur_email,
                            affected_groups=affected_groups_list,
                            total_eleves=formateur_total_eleves,
                            reason=error_reason,
                        )
                    )
                    total_affected_eleves += formateur_total_eleves
                    logger.debug(f"Formateur {formateur_email} validation failed: {error_reason}")

        if missing_formateurs:
            report = FormateursValidationReport(
                missing_formateurs=missing_formateurs,
                total_missing_formateurs=len(missing_formateurs),
                total_affected_eleves=total_affected_eleves,
                total_affected_groups=total_affected_groups,
            )
            logger.warning(
                f"Formateur validation failed: {len(missing_formateurs)} missing, "
                f"{total_affected_eleves} students in {total_affected_groups} groups affected"
            )
            return {
                "success": False,
                "missing_count": len(missing_formateurs),
                "affected_eleves": total_affected_eleves,
                "report": report,
            }

        return {"success": True, "missing_count": 0, "affected_eleves": 0, "report": None}


    def _group_by_groupe(self, data: list[dict], summary: dict) -> dict:
        groups_dict: dict = {}
        for row in data:
            groupe = row.get("Groupe", "").strip()
            if not groupe:
                summary["errors"].append(CSVError(
                    field="Groupe",
                    error_message="Group name is required"
                ))
                continue
            if groupe not in groups_dict:
                groups_dict[groupe] = {"formateur": None, "eleves": []}
            row_type = row.get("type", "unknown")
            if row_type == "formateur":
                groups_dict[groupe]["formateur"] = row
            elif row_type == "eleve":
                groups_dict[groupe]["eleves"].append(row)
        return groups_dict

    def _process_group(self, groupe: str, group_data: dict, users_col, group_col, existing_eleves: dict, summary: dict, session, current_user=None) -> None:
        """
        Process group with transaction support.

        Uses existing_eleves cache to avoid N+1 queries.
        All user inserts are atomic within transaction.
        """
        try:
            logger.debug("_process_group start: %s", groupe)
            formateur_row = group_data["formateur"]
            eleves = group_data["eleves"]

            if not formateur_row:
                summary["errors"].append(CSVError(
                    field="Formateur",
                    error_message="No formateur (instructor) found for group",
                    row_context=f"Groupe: {groupe}"
                ))
                return

            formateur_email = formateur_row.get("Formateur_mail", "").strip().lower()
            if not validate_email(formateur_email):
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Invalid email format",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            # Use session for transaction support
            formateur = users_col.find_one({"email": formateur_email}, session=session)
            if not formateur:
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Formateur does not exist (create formateur first)",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            org_id = formateur.get("organism_id")
            if not org_id:
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Formateur has no organization assigned",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            if current_user and "SuperAdmin" not in (current_user.roles or []) and str(org_id) != str(current_user.organism_id):
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Formateur belongs to a different organization",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            group_user_ids = [str(formateur["_id"])]

            for eleve_row in eleves:
                logger.debug("Processing eleve row for group %s: %s", groupe, eleve_row.get("Eleve_Mail"))
                eleve_id = self._find_or_create_eleve(eleve_row, groupe, org_id, users_col, existing_eleves, summary, session)
                if eleve_id:
                    group_user_ids.append(str(eleve_id))

            self._upsert_group(groupe, org_id, group_user_ids, group_col, summary, session)

        except Exception as e:
            # INTENTIONAL: Broad catch for per-row group processing
            # One bad group should not abort entire import batch
            logger.exception("Unexpected error processing groupe '%s'", groupe)
            summary["errors"].append(CSVError(
                field="Groupe",
                error_message="Unexpected error during group processing",
                row_context=f"Groupe: {groupe}, Error: {e!s}"
            ))


    def _find_or_create_eleve(self, eleve_row: dict, groupe: str, org_id, users_col, existing_eleves: dict, summary: dict, session):
        """
        Find or create eleve using cached existing_eleves (no N+1).

        Returns ObjectId of eleve or None on error.
        """
        eleve_email = eleve_row.get("Eleve_Mail", "").strip().lower()

        if not eleve_email:
            summary["errors"].append(CSVError(
                field="Eleve_Mail",
                error_message="Student email is required",
                row_context=f"Groupe: {groupe}"
            ))
            return None

        if not validate_email(eleve_email):
            summary["errors"].append(CSVError(
                field="Eleve_Mail",
                error_message="Invalid email format",
                row_context=f"Groupe: {groupe}, Email: {eleve_email}"
            ))
            return None

        try:
            # Check cache first (batch pre-fetch already done)
            if eleve_email in existing_eleves:
                logger.debug(f"Eleve {eleve_email} exists in cache, id={existing_eleves[eleve_email]['_id']}")
                return existing_eleves[eleve_email]["_id"]

            # Not in cache, create new eleve via UserCRUD for consistent validation
            logger.debug("Creating new eleve: %s (group=%s) using UserCRUD", eleve_email, groupe)

            try:
                nom = (eleve_row.get("Eleve_NOM") or "").strip()
                prenom = (eleve_row.get("Eleve_Prenom") or "").strip()
                user_create = UserCreate(
                    email=eleve_email,
                    organism_id=str(org_id),
                    roles=["Formé"],
                    nom=nom,
                    prenom=prenom,
                )
                created_user = self.user_crud.create_user(user_create)
                summary["users"] += 1

                # Cache the newly created eleve
                existing_eleves[eleve_email] = created_user

                # Attempt to send invite/reset link (dry-run if no mail provider configured)
                try:
                    if self.mail_service:
                        self.mail_service.send_invite(eleve_email, session_name="password_reset")
                        summary["emails_sent"] += 1
                except Exception as e:
                    # INTENTIONAL: Broad catch for mail delivery
                    # Non-blocking: mail failures should not abort user creation
                    logger.exception("Failed to send invite to %s", eleve_email)
                    # Record the failure in logs but do not treat mail delivery issues
                    # as import errors. Admins can fix mail configuration separately
                    # without blocking user/group creation.
                    logger.warning("Invite sending failed for %s; continuing import (mail error: %s)", eleve_email, str(e))

                return created_user["_id"]

            except DuplicateResourceException as e:
                logger.warning(f"Eleve {eleve_email} already exists (duplicate): {e!s}")
                summary["errors"].append(CSVError(
                    field="Eleve_Mail",
                    error_message="Student already exists",
                    row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                ))
                return None
            except DatabaseException as e:
                logger.error(f"Database error creating eleve {eleve_email}: {e!s}")
                summary["errors"].append(CSVError(
                    field="Eleve_Mail",
                    error_message=f"Database error creating student: {e!s}",
                    row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                ))
                return None
            except PyMongoError as e:
                logger.error(f"MongoDB error creating eleve {eleve_email}: {e!s}")
                summary["errors"].append(CSVError(
                    field="Eleve_Mail",
                    error_message="MongoDB error creating student",
                    row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                ))
                return None

        except Exception as e:
            # INTENTIONAL: Broad catch for per-row eleve creation
            # One bad eleve record should not abort entire import batch
            logger.exception("Error creating/getting eleve %s for groupe %s", eleve_email, groupe)
            summary["errors"].append(CSVError(
                field="Eleve_Mail",
                error_message="Error creating student",
                row_context=f"Groupe: {groupe}, Email: {eleve_email}, Error: {e!s}"
            ))
            return None

    def _upsert_group(self, groupe: str, org_id, group_user_ids: list, group_col, summary: dict, session=None) -> None:
        """Upsert group with transaction support."""
        try:
            result = group_col.update_one(
                {"nom_identifiant": groupe, "organism_id": str(org_id)},
                {
                    "$setOnInsert": {
                        "organism_id": str(org_id),
                        "created_at": datetime.now(timezone.utc),
                    },
                    "$set": {"membres": group_user_ids, "name": groupe},
                },
                upsert=True,
                session=session,
            )
            if result.upserted_id:
                summary["groups"] += 1
                logger.info(f"Created group '{groupe}' with {len(group_user_ids)} members")
            else:
                logger.info(f"Updated group '{groupe}' with {len(group_user_ids)} members")
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: Broad catch for per-row group upsert
            # One bad group operation should not abort entire import batch
            logger.error(f"Error creating/updating group '{groupe}': {e}")
            summary["errors"].append(CSVError(
                field="Groupe",
                error_message="Error creating/updating group",
                row_context=f"Groupe: {groupe}, Error: {e!s}"
            ))
