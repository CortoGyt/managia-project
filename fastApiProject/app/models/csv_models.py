"""Pydantic models for CSV import/export operations."""

from typing import Literal

from pydantic import BaseModel, Field


class CSVRowData(BaseModel):
    """
    One row from a CSV import preview, as echoed back to POST /confirm.

    Mirrors exactly the shape produced by CsvService._group_rows() (the
    preview step). All fields are required so a malformed or hand-crafted
    payload   a missing key, a typo'd column name, a client bug that skips
    /process entirely   is rejected with a clear 422 at the API boundary,
    instead of silently defaulting to "" via dict.get() deeper in
    csv_service.py and creating users with blank names.

    Deliberately NOT EmailStr on Formateur_mail/Eleve_Mail: depending on
    "type", one of the two is legitimately empty (a "formateur" row's
    Eleve_Mail is empty unless that same CSV row also carries a student).
    Email format is already validated upstream via EMAIL_REGEX, surfaced
    here through formateur_email_error/email_error - this model closes the
    "wrong shape" gap, not a re-validation of email syntax.
    """
    Groupe: str = Field(..., min_length=1)
    Formateur_NOM: str
    Formateur_Prénom: str
    Formateur_mail: str
    Eleve_NOM: str
    Eleve_Prenom: str
    Eleve_Mail: str
    formateur_email_error: bool
    email_error: bool
    type: Literal["formateur", "eleve"]


class CSVError(BaseModel):
    """Structured error from CSV processing with location and context."""
    field: str = Field(..., description="The CSV field/column that caused the error")
    error_message: str = Field(..., description="Human-readable error description")
    row_context: str | None = Field(
        default=None,
        description="Context about which row/group failed (e.g., 'Groupe: Group1, Eleve: student@example.com')"
    )


class CSVPreviewResponse(BaseModel):
    """Response from CSV preview endpoint."""
    success: bool = Field(..., description="Whether preview was successful")
    count: int = Field(default=0, description="Number of rows parsed")
    invalid_emails: int = Field(default=0, description="Number of rows with invalid emails")
    preview: list[dict] = Field(default_factory=list, description="Grouped preview data")
    errors: list[CSVError] = Field(
        default_factory=list,
        description="Any validation errors encountered during parsing"
    )


class CSVImportResponse(BaseModel):
    """Response from CSV confirm import endpoint."""
    success: bool = Field(..., description="Whether import was successful")
    users: int = Field(default=0, description="Number of users created")
    groups: int = Field(default=0, description="Number of groups created/updated")
    emails_sent: int = Field(default=0, description="Number of invitation emails sent")
    errors: list[CSVError] = Field(
        default_factory=list,
        description="List of errors encountered during import, per-row with field information"
    )


class AffectedGroup(BaseModel):
    """Group affected by a missing formateur."""
    groupe_name: str = Field(..., description="Name of the group")
    eleve_count: int = Field(..., description="Number of students in this group")


class FormateursValidationError(BaseModel):
    """Per-formateur validation report: missing formateur with affected groups."""
    formateur_email: str = Field(..., description="Email of missing formateur")
    affected_groups: list[AffectedGroup] = Field(
        ...,
        description="Groups affected by this missing formateur"
    )
    total_eleves: int = Field(..., description="Total students affected across all groups")
    reason: str | None = Field(
        default=None,
        description="Reason for validation failure: 'not_found' or 'wrong_organization'"
    )


class FormateursValidationReport(BaseModel):
    """Validation report for formateurs during CSV preview."""
    missing_formateurs: list[FormateursValidationError] = Field(
        ...,
        description="List of missing formateurs and their impact"
    )
    total_missing_formateurs: int = Field(..., description="Count of missing formateurs")
    total_affected_eleves: int = Field(..., description="Total students affected by missing formateurs")
    total_affected_groups: int = Field(..., description="Total groups affected")


class CSVPreviewResponseWithValidation(BaseModel):
    """Extended preview response that can include formateur validation report."""
    success: bool = Field(..., description="Whether preview was successful (formateurs validated)")
    count: int = Field(default=0, description="Number of rows parsed")
    invalid_emails: int = Field(default=0, description="Number of rows with invalid emails")
    preview: list[dict] = Field(default_factory=list, description="Grouped preview data (empty if validation failed)")
    errors: list[CSVError] = Field(
        default_factory=list,
        description="Any validation errors encountered during parsing"
    )
    formateurs_validation: FormateursValidationReport | None = Field(
        default=None,
        description="Formateurs validation report (present if any formateurs missing)"
    )
