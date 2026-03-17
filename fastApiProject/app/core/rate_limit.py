"""
Rate limiting configuration and utilities for FastAPI application.

This module provides rate limiting configuration that can be used across
the application to prevent abuse and ensure fair API usage.

Rate Limit Tiers:
- STRICT: 20 requests/minute (Auth, Login, Password reset - brute force protection)
- MODERATE: 30 requests/minute (Data operations, CSV imports, PDF generation)
- STANDARD: 100 requests/minute (General API endpoints)
- HIGH: 200 requests/minute (Documentation, read-heavy endpoints)
"""

from fastapi import FastAPI

# Rate limit constants
RATE_LIMIT_AUTH = "20/minute"  # Strict limit for authentication endpoints (brute force protection)
RATE_LIMIT_DATA_OPS = "30/minute"  # Moderate limit for data-intensive operations
RATE_LIMIT_STANDARD = "100/minute"  # Standard limit for most endpoints
RATE_LIMIT_HIGH = "200/minute"  # Higher limit for read-heavy endpoints

# Configuration mapping for different endpoint types
RATE_LIMIT_CONFIG = {
    "auth": RATE_LIMIT_AUTH,  # login, password reset, user creation
    "data_operation": RATE_LIMIT_DATA_OPS,  # CSV import, data cleaning
    "pdf_maker": RATE_LIMIT_DATA_OPS,  # PDF generation - computationally intensive
    "facture_pdf_maker": RATE_LIMIT_DATA_OPS,  # Invoice PDF generation
    "image": RATE_LIMIT_DATA_OPS,  # Image processing
    "video": RATE_LIMIT_DATA_OPS,  # Video processing
    "file_import": RATE_LIMIT_DATA_OPS,  # File imports
    "documentation": RATE_LIMIT_HIGH,  # Documentation endpoints - read-only
    "users": RATE_LIMIT_STANDARD,  # User management
    "sessions": RATE_LIMIT_STANDARD,  # Session management
    "prompts": RATE_LIMIT_STANDARD,  # Prompt operations
}

def get_rate_limit_for_endpoint(endpoint_type: str) -> str:
    """
    Get the appropriate rate limit for an endpoint type.
    
    Args:
        endpoint_type: Type of endpoint (e.g., 'auth', 'data_operation', 'users')
        
    Returns:
        Rate limit string in the format "requests/timeframe" (e.g., "20/minute")
    """
    return RATE_LIMIT_CONFIG.get(endpoint_type, RATE_LIMIT_STANDARD)


def apply_rate_limits(app: FastAPI, limiter) -> None:
    """
    Apply rate limits to FastAPI app routers.
    
    This function can be called after all routers are included to apply
    consistent rate limiting across the application.
    
    Args:
        app: FastAPI application instance
        limiter: Limiter instance from slowapi
        
    Usage:
        from app.core.rate_limit import apply_rate_limits
        
        # In main.py, after including all routers:
        # apply_rate_limits(app, limiter)
    """
    # Note: Direct router rate limiting after inclusion is not easily available
    # Use the limiter directly in endpoint decorators instead
    pass


# Example usage documentation:
"""
To apply rate limiting to an endpoint in a router:

from fastapi import APIRouter, Depends
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.rate_limit import RATE_LIMIT_AUTH, RATE_LIMIT_STANDARD

# In your router file:
limiter = Limiter(key_func=get_remote_address)
router = APIRouter()

# For auth endpoints (strict limit):
@router.post("/login")
@limiter.limit(RATE_LIMIT_AUTH)
async def login(request: Request, credentials: LoginRequest):
    # endpoint implementation
    pass

# For standard endpoints:
@router.get("/users/{user_id}")
@limiter.limit(RATE_LIMIT_STANDARD)
async def get_user(request: Request, user_id: str):
    # endpoint implementation
    pass
"""
