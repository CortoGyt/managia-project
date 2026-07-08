"""Pydantic models for CSV import/export operations."""

from pydantic import BaseModel, Field
from typing import List, Optional, Any


class CSVError(BaseModel):
    """Structured error from CSV processing with location and context."""
    field: str = Field(..., description="The CSV field/column that caused the error")
    error_message: str = Field(..., description="Human-readable error description")
    row_context: Optional[str] = Field(
        default=None,
        description="Context about which row/group failed (e.g., 'Groupe: Group1, Eleve: student@example.com')"
    )


class CSVPreviewResponse(BaseModel):
    """Response from CSV preview endpoint."""
    success: bool = Field(..., description="Whether preview was successful")
    count: int = Field(default=0, description="Number of rows parsed")
    invalid_emails: int = Field(default=0, description="Number of rows with invalid emails")
    preview: List[dict] = Field(default_factory=list, description="Grouped preview data")
    errors: List[CSVError] = Field(
        default_factory=list,
        description="Any validation errors encountered during parsing"
    )


class CSVImportResponse(BaseModel):
    """Response from CSV confirm import endpoint."""
    success: bool = Field(..., description="Whether import was successful")
    users: int = Field(default=0, description="Number of users created")
    groups: int = Field(default=0, description="Number of groups created/updated")
    emails_sent: int = Field(default=0, description="Number of invitation emails sent")
    errors: List[CSVError] = Field(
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
    affected_groups: List[AffectedGroup] = Field(
        ...,
        description="Groups affected by this missing formateur"
    )
    total_eleves: int = Field(..., description="Total students affected across all groups")


class FormateursValidationReport(BaseModel):
    """Validation report for formateurs during CSV preview."""
    missing_formateurs: List[FormateursValidationError] = Field(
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
    preview: List[dict] = Field(default_factory=list, description="Grouped preview data (empty if validation failed)")
    errors: List[CSVError] = Field(
        default_factory=list,
        description="Any validation errors encountered during parsing"
    )
    formateurs_validation: Optional[FormateursValidationReport] = Field(
        default=None,
        description="Formateurs validation report (present if any formateurs missing)"
    )
