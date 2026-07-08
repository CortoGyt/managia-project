"""
Audit logging constants and utilities for compliance-critical write operations.

Phase 6B Scope: 20 audit points across 5 categories
- Authentication (3): login success/failure, logout
- User Management (4): create, update, delete, password reset
- Organisme Management (8): CRUD + admin assignment + group management
- CSV Import (3): confirm, errors
- Admin Operations (2): model toggle

Out of Scope (future phases):
- Session management (operational, not compliance)
- Content generation (not write operations)
- Comments (low value)
- Read operations, internal cache operations

Pattern: [AUDIT] {ACTION} | Actor: {actor} | Target: {target} | Org: {org_id} | Details: {details} | Result: {result}

Security: Never log passwords, tokens, or sensitive content.
"""

from enum import Enum
from typing import Dict, Any, Optional


class AuditAction(str, Enum):
    """Enumeration of auditable actions (Phase 6B scope: compliance-critical write operations)."""

    # AUTHENTICATION (3)
    USER_LOGIN = "USER_LOGIN"
    USER_LOGIN_FAILED = "USER_LOGIN_FAILED"
    USER_LOGOUT = "USER_LOGOUT"

    # USER MANAGEMENT (4)
    USER_CREATE = "USER_CREATE"
    USER_UPDATE = "USER_UPDATE"
    USER_DELETE = "USER_DELETE"
    USER_PASSWORD_RESET = "USER_PASSWORD_RESET"

    # ORGANISME MANAGEMENT (8)
    ORGANISME_CREATE = "ORGANISME_CREATE"
    ORGANISME_UPDATE = "ORGANISME_UPDATE"
    ORGANISME_DELETE = "ORGANISME_DELETE"
    ORGANISME_ADMIN_ADD = "ORGANISME_ADMIN_ADD"
    ORGANISME_ADMIN_REMOVE = "ORGANISME_ADMIN_REMOVE"
    ORGANISME_ADMIN_PRIMARY_TRANSFER = "ORGANISME_ADMIN_PRIMARY_TRANSFER"
    ORGANISME_GROUP_ADD = "ORGANISME_GROUP_ADD"
    ORGANISME_GROUP_DELETE = "ORGANISME_GROUP_DELETE"

    # CSV IMPORT (4)
    CSV_IMPORT_PROCESS = "CSV_IMPORT_PROCESS"
    CSV_IMPORT_CONFIRM = "CSV_IMPORT_CONFIRM"
    CSV_IMPORT_ERROR = "CSV_IMPORT_ERROR"

    # ADMIN OPERATIONS (2)
    ADMIN_MODEL_TOGGLE = "ADMIN_MODEL_TOGGLE"


class AuditResult(str, Enum):
    """Result status for audit events."""
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    PARTIAL = "PARTIAL"  # For operations with partial success (e.g., CSV with some errors)


def build_audit_log(
    action: AuditAction,
    actor_email: str,
    target: Optional[str] = None,
    org_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    result: AuditResult = AuditResult.SUCCESS,
    error_reason: Optional[str] = None,
) -> str:
    """
    Build structured audit log message.

    Args:
        action: AuditAction enum value
        actor_email: Email of user performing action
        target: Target of action (email, ID, name) - optional
        org_id: Organisation ID - optional but recommended
        details: Additional context dict (count, fields changed, etc.)
        result: SUCCESS, FAILURE, or PARTIAL
        error_reason: Human-readable error reason (for failures)

    Returns:
        str: Formatted audit log message suitable for logging

    Example:
        log_msg = build_audit_log(
            action=AuditAction.USER_CREATE,
            actor_email="admin@org.com",
            target="newuser@org.com",
            org_id="org123",
            details={"role": "Formateur", "groupe": "Group1"},
            result=AuditResult.SUCCESS
        )
        logger.info(log_msg)
    """
    parts = [f"[AUDIT] {action.value}"]

    if actor_email:
        parts.append(f"Actor: {actor_email}")

    if target:
        parts.append(f"Target: {target}")

    if org_id:
        parts.append(f"Org: {org_id}")

    if details:
        # Format details dict as key=value pairs
        detail_str = " | ".join([f"{k}={v}" for k, v in details.items()])
        parts.append(f"Details: {detail_str}")

    if error_reason and result == AuditResult.FAILURE:
        parts.append(f"Error: {error_reason}")

    parts.append(f"Result: {result.value}")

    return " | ".join(parts)
