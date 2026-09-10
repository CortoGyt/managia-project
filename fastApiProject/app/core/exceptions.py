"""
Custom exception classes for the FastAPI application.

These exceptions are designed to provide consistent error handling across the application
while preventing information leaks to clients. All exceptions log detailed information
internally but return sanitized messages to API users.
"""

from fastapi import HTTPException, status


class AppException(Exception):
    """Base exception class for application errors."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail: str | None = None,
        log_details: str | None = None
    ):
        """
        Initialize an app exception.

        Args:
            message: User-friendly error message (safe to expose to API clients)
            status_code: HTTP status code to return
            detail: Alias for message (for FastAPI compatibility)
            log_details: Detailed error message for internal logging (kept from API response)
        """
        self.message = message or detail
        self.status_code = status_code
        self.log_details = log_details or message
        super().__init__(self.log_details)

    def to_http_exception(self) -> HTTPException:
        """Convert to FastAPI HTTPException with sanitized detail."""
        return HTTPException(
            status_code=self.status_code,
            detail=self.message  # Only user-friendly message is exposed
        )


class ValidationException(AppException):
    """Raised when input validation fails."""

    def __init__(self, message: str, log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            log_details=log_details or message
        )


class AuthenticationException(AppException):
    """Raised when authentication fails."""

    def __init__(self, message: str = "Authentication failed", log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            log_details=log_details or message
        )


class AuthorizationException(AppException):
    """Raised when user lacks required permissions."""

    def __init__(self, message: str = "Insufficient permissions", log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            log_details=log_details or message
        )


class ResourceNotFoundException(AppException):
    """Raised when a requested resource is not found."""

    def __init__(self, resource_type: str = "Resource", log_details: str | None = None):
        message = f"{resource_type} not found"
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            log_details=log_details or message
        )


class DuplicateResourceException(AppException):
    """Raised when attempting to create a duplicate resource."""

    def __init__(self, resource_type: str = "Resource", log_details: str | None = None):
        message = f"{resource_type} already exists"
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            log_details=log_details or message
        )


class DatabaseException(AppException):
    """Raised when database operations fail."""

    def __init__(self, message: str = "Database operation failed", log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            log_details=log_details or message
        )


class ExternalServiceException(AppException):
    """Raised when external service calls fail."""

    def __init__(self, service_name: str, log_details: str | None = None):
        message = "External service temporarily unavailable"
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            log_details=f"{service_name} failed: {log_details}" if log_details else f"{service_name} failed"
        )


class InvalidFileException(AppException):
    """Raised when file upload/processing fails."""

    def __init__(self, message: str, log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            log_details=log_details or message
        )


# Exception mapping for common scenarios
EXCEPTION_MAP = {
    "email_exists": DuplicateResourceException("Email", "Attempted to create user with existing email"),
    "user_not_found": ResourceNotFoundException("User"),
    "session_not_found": ResourceNotFoundException("Session"),
    "auth_failed": AuthenticationException("Invalid credentials"),
    "not_configured": AuthenticationException(
        "Account not configured",
        "User attempted login with unconfigured account"
    ),
    "account_disabled": AuthorizationException("Account disabled"),
}
