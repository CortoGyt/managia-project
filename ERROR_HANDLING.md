# Consistent Error Handling & Information Security

## Overview

Implemented comprehensive error handling system to prevent information leaks while maintaining excellent debugging capabilities. All errors are logged internally with full context, but only safe, generic messages are returned to API clients.

## Key Improvements

### 1. **Custom Exception Classes** (`app/core/exceptions.py`)

Standardized exception hierarchy replacing generic HTTPExceptions:

- **ValidationException** (400) - Input validation failures
- **AuthenticationException** (401) - Auth failures  
- **AuthorizationException** (403) - Permission denied
- **ResourceNotFoundException** (404) - Resource not found
- **DuplicateResourceException** (409) - Duplicate resource
- **DatabaseException** (500) - DB operation errors
- **ExternalServiceException** (503) - External service failures
- **InvalidFileException** (400) - File upload/processing errors

Each exception carries:
- `message`: User-friendly response (safe to expose)
- `log_details`: Full technical details (internal logging only)
- `status_code`: Appropriate HTTP status

### 2. **Centralized Error Handler** (`app/core/error_handler.py`)

Features:
- **Global exception handler** - Converts AppExceptions to safe HTTP responses
- **Validation error handler** - Pydantic validation errors without exposing structure
- **Security logging** - Logs failed logins/unauthorized access without exposing emails
- **Database error logging** - Logs DB issues without exposing data
- **File operation logging** - Tracks file operations safely
- **Request tracking** - Optional request IDs for debugging

### 3. **Information Leak Prevention**

#### Before:
```python
# ❌ Exposes exception details and user information
raise HTTPException(
    detail=f"Error creating user {user_data.email}: {e}"
)
logger.error(f"Error creating user {user_data.email}: {e}")
```

#### After:
```python
# ✅ Safe client message, detailed internal logging
raise DatabaseException(
    "User creation failed",
    log_details=f"Error creating user: {str(e)[:200]}"
)
# Logs internally: full details
# Returns to client: generic "User creation failed"
```

### 4. **Security Event Logging**

Dedicated security logging without exposing sensitive data:

```python
# Usage
log_security_event("failed_login", username, reason="invalid_credentials")

# Logs internally with hashed identifier:
# Security event [failed_login]: user_id_hash=3847 | reason=invalid_credentials
```

### 5. **Updated Endpoints**

#### Login Endpoint (`app/api/endpoints/login.py`)
- ✅ Uses `AuthenticationException` for failed login
- ✅ Uses `AuthorizationException` for disabled accounts
- ✅ Logs security events for failed attempts
- ✅ Returns generic error instead of exposing user lookup results

#### User CRUD (`app/crud/users_crud.py`)
- ✅ `DuplicateResourceException` for duplicate emails
- ✅ `ResourceNotFoundException` for missing users
- ✅ `DatabaseException` for operation failures
- ✅ Hashed user identifiers in logs

#### CSV Import (`app/api/endpoints/csv_import.py`)
- ✅ `InvalidFileException` for file format/size errors
- ✅ `ValidationException` for data validation
- ✅ Safe file operation logging
- ✅ No exposure of file content or parsing details

## Error Response Format

All errors return standardized JSON:

```json
{
  "error": "ValidationException",
  "message": "Invalid request parameters. Please check your input.",
  "status": 422,
  "request_id": "abc123def456",
  "field_count": 3
}
```

## Integration

### Application Setup (`main.py`)

```python
from app.core.exceptions import AppException
from app.core.error_handler import app_exception_handler, validation_exception_handler

# Register global handlers
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
```

### Using in Endpoints

```python
from app.core.exceptions import ValidationException, AuthenticationException
from app.core.error_handler import log_security_event

@router.post("/login")
async def login(credentials: LoginRequest):
    if not user:
        log_security_event("failed_login", credentials.email, reason="user_not_found")
        raise AuthenticationException(
            "Invalid email or password",
            log_details=f"User not found: {credentials.email}"
        )
```

## Logging Best Practices

### Security Events
```python
log_security_event("failed_login", user_email, reason="invalid_credentials")
log_security_event("unauthorized_access", user_id, resource="documents", action="delete")
```

### Database Operations  
```python
log_database_error("insert", "users_db", error="duplicate_key")
log_database_error("update", "sessions_db", session_id="123", records_affected=5)
```

### File Operations
```python
log_file_operation("upload", filename="data.csv", size=1024000)
log_file_operation("parse", filename="data.csv", error="encoding_error")
```

## Information Protection Checklist

- ✅ No user emails in error responses
- ✅ No database queries in error responses  
- ✅ No file contents in error messages
- ✅ No exception stack traces to clients
- ✅ Security events logged with hashed identifiers
- ✅ Detailed logging for internal debugging
- ✅ Standardized HTTP status codes
- ✅ Request tracing via request IDs

## Migration Checklist

For other endpoints, migrate from HTTPException to typed exceptions:

1. Replace generic HTTPException with specific type:
   ```python
   # Before
   raise HTTPException(status_code=404, detail="Not found")
   
   # After  
   raise ResourceNotFoundException("Item", log_details="Item ID 123 not found")
   ```

2. Add appropriate logging:
   ```python
   from app.core.error_handler import log_security_event
   
   log_security_event("event_type", identifier, **context)
   ```

3. Never expose:
   - User emails/identifiers
   - Database structure
   - File contents
   - Exception messages
   - API implementation details

## Testing Error Responses

```python
# Test that endpoint returns safe message
response = client.post("/login", json={"email": "test@test.com", "password": "wrong"})
assert response.status_code == 401
assert "invalid_credentials" not in response.json().get("message")
assert "user@test.com" not in response.json().get("message")
```

## Future Enhancements

- [ ] Centralized error monitoring (Sentry/DataDog)
- [ ] Error rate alerting for security events  
- [ ] Audit trail for sensitive operations
- [ ] Error classification dashboards
- [ ] Automated response templates
