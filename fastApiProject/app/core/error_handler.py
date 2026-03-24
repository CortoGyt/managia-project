"""
Centralized error handling and response formatting for the FastAPI application.

This module provides consistent error handling across all endpoints, ensuring:
- Detailed logging for debugging
- Safe, generic error messages for clients
- Prevention of information leaks
- Standardized error response format
"""

from typing import Optional, Any, Dict
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from app.core.logger import get_logger
from app.core.exceptions import AppException

logger = get_logger(__name__)


class ErrorResponse:
    """Standardized error response format for API clients."""
    
    @staticmethod
    def format(
        error_type: str,
        message: str,
        status_code: int,
        request_id: Optional[str] = None,
        additional_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Format an error response.
        
        Args:
            error_type: Type of error (e.g., 'validation_error', 'not_found')
            message: User-friendly error message
            status_code: HTTP status code
            request_id: Optional request ID for tracking
            additional_info: Optional additional context for client
            
        Returns:
            Formatted error response dictionary
        """
        response = {
            "error": error_type,
            "message": message,
            "status": status_code
        }
        
        if request_id:
            response["request_id"] = request_id
            
        if additional_info:
            response.update(additional_info)
            
        return response


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    Global exception handler for AppException and its subclasses.
    
    Logs detailed error information internally while returning a safe
    user-friendly message to the client.
    """
    request_id = request.headers.get("X-Request-ID", "unknown")
    
    # Log full details internally for debugging
    logger.error(
        f"Application error [request_id={request_id}]: {exc.log_details}",
        exc_info=None
    )
    
    # Return safe response to client
    error_response = ErrorResponse.format(
        error_type=exc.__class__.__name__,
        message=exc.message,
        status_code=exc.status_code,
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:
    """
    Handler for Pydantic validation errors.
    
    Extracts relevant validation information without exposing
    internal structure or sensitive data.
    """
    request_id = request.headers.get("X-Request-ID", "unknown")
    
    # Log detailed validation errors
    logger.error(f"🔴 VALIDATION ERROR on {request.url.path}")
    logger.error(f"Validation error [request_id={request_id}]: {len(exc.errors())} error(s) in request")
    
    # Extract field errors for client response
    field_errors = []
    for error in exc.errors():
        logger.error(f"  ❌ Location: {error['loc']}")
        logger.error(f"     Message: {error['msg']}")
        logger.error(f"     Type: {error['type']}")
        logger.error(f"     Full: {error}")
        
        # Build user-friendly field error
        field_path = " → ".join(str(loc) for loc in error['loc'])
        field_errors.append({
            "field": field_path,
            "message": error['msg'],
            "type": error['type']
        })
    
    # Return response with field-level details
    error_response = ErrorResponse.format(
        error_type="validation_error",
        message=f"Invalid request: {len(exc.errors())} validation error(s)",
        status_code=422,
        request_id=request_id,
        additional_info={"errors": field_errors}
    )
    
    return JSONResponse(
        status_code=422,
        content=error_response
    )


def log_security_event(event_type: str, user_identifier: str, **details):
    """
    Log security-relevant events without exposing sensitive information.
    
    Args:
        event_type: Type of security event (e.g., 'failed_login', 'unauthorized_access')
        user_identifier: User identifier (email, username, or ID)
        **details: Additional non-sensitive context about the event
    """
    logger.warning(
        f"Security event [{event_type}]: user_id_hash={hash(user_identifier) % 10000} | {' | '.join(f'{k}={v}' for k, v in details.items())}"
    )


def log_database_error(operation: str, collection: str, **context):
    """
    Log database errors with context for debugging.
    
    Avoids logging actual data, only logs operation and context.
    
    Args:
        operation: Type of operation (e.g., 'insert', 'find', 'update')
        collection: Collection name
        **context: Additional context (timestamps, counts, etc.)
    """
    logger.error(
        f"Database error: operation={operation}, collection={collection} | {' | '.join(f'{k}={v}' for k, v in context.items())}"
    )


def log_file_operation(operation: str, filename: str = None, size: int = None, **context):
    """
    Log file operations safely.
    
    Args:
        operation: Type of operation (e.g., 'upload', 'parse', 'process')
        filename: Original filename (sanitized)
        size: File size in bytes
        **context: Additional context
    """
    sanitized_filename = filename.split('\\')[-1].split('/')[-1] if filename else "unknown"
    log_parts = [f"operation={operation}", f"filename={sanitized_filename}"]
    
    if size:
        log_parts.append(f"size_bytes={size}")
        
    log_parts.extend(f"{k}={v}" for k, v in context.items())
    
    logger.info(f"File operation: {' | '.join(log_parts)}")


# Mapping of error types to appropriate response status codes
ERROR_STATUS_CODES = {
    "validation": 400,
    "authentication": 401,
    "authorization": 403,
    "not_found": 404,
    "conflict": 409,
    "internal_error": 500,
    "external_service": 503,
}
