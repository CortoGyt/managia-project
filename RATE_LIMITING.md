# Rate Limiting Implementation

## Overview
Rate limiting has been implemented to protect the API from abuse and ensure fair usage across all clients.

## Changes Made

### 1. **Dependencies Added**
- Added `slowapi==0.1.9` to `requirements.txt` (alphabetically sorted)

### 2. **Main Application (main.py)**
- Imported `Limiter` from `slowapi`
- Created a global `Limiter` instance using IP address-based rate limiting (`get_remote_address`)
- Added rate limit exception handler that returns 429 status code
- Applied rate limiting to health check endpoints:
  - `GET /` - 100 requests/minute
  - `GET /health` - 100 requests/minute

### 3. **Rate Limit Configuration Module (app/core/rate_limit.py)**
- Created centralized rate limiting configuration
- Defined rate limit tiers:
  - **STRICT**: 20 requests/minute - Auth/login endpoints (brute force protection)
  - **MODERATE**: 30 requests/minute - Data operations (CSV imports, PDF generation)
  - **STANDARD**: 100 requests/minute - General API endpoints
  - **HIGH**: 200 requests/minute - Documentation/read-heavy endpoints
- Provided configuration mapping for different endpoint types
- Included example usage documentation

### 4. **Protected Endpoints**

#### Login/Auth Router (app/api/endpoints/login.py)
- **POST /login/token**: 20 requests/minute (STRICT - brute force protection)
- **GET /login/logout**: 100 requests/minute (STANDARD)
- **GET /login/protected-route**: 100 requests/minute (STANDARD)

#### CSV Import Router (app/api/endpoints/csv_import.py)
- **POST /import_user/process**: 30 requests/minute (MODERATE - computationally intensive)
- **POST /import_user/confirm**: 30 requests/minute (MODERATE - database writes)

## Installation

Install the required dependencies:
```bash
pip install -r requirements.txt
```

Or install slowapi specifically:
```bash
pip install slowapi==0.1.9
```

## Usage

### Applying Rate Limits to Existing Endpoints

To add rate limiting to an endpoint, use the limiter decorator:

```python
from fastapi import APIRouter, Request, Depends
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.rate_limit import RATE_LIMIT_STANDARD, RATE_LIMIT_AUTH

# Create limiter for your router
limiter = Limiter(key_func=get_remote_address)
router = APIRouter()

# Apply to endpoint
@router.post("/some-endpoint")
@limiter.limit(RATE_LIMIT_STANDARD)
async def some_endpoint(request: Request, param: str):
    # Endpoint implementation
    pass
```

### Rate Limit Constants

Import from `app.core.rate_limit`:
```python
from app.core.rate_limit import (
    RATE_LIMIT_AUTH,       # 20/minute
    RATE_LIMIT_DATA_OPS,   # 30/minute
    RATE_LIMIT_STANDARD,   # 100/minute
    RATE_LIMIT_HIGH,       # 200/minute
)
```

## Rate Limit Response

When a rate limit is exceeded, clients receive a 429 (Too Many Requests) response:

```json
{
  "detail": "Rate limit exceeded: 20 per 1 minute"
}
```

## Future Enhancements

### Recommended Next Steps:
1. **Apply to remaining endpoints**: Add rate limiting to other routers (users, sessions, prompts, etc.)
2. **Admin API key bypass**: Implement mechanism for admin API keys to bypass rate limits
3. **Persistence**: Consider using Redis for distributed rate limiting if scaling to multiple instances
4. **Dynamic limits**: Allow per-user rate limits based on subscription tier
5. **Monitoring**: Track rate limit hits for analytics and security monitoring

### Endpoints Priority for Rate Limiting:
- **HIGH PRIORITY** (Security-sensitive):
  - User creation and password reset
  - Authentication endpoints ✓ (done)
  - Sensitive data operations

- **MEDIUM PRIORITY** (Resource-intensive):
  - PDF generation ✓ (data ops applies)
  - Image/video processing ✓ (data ops applies)
  - Data imports ✓ (CSV import done)
  - Large file uploads

- **LOW PRIORITY** (Read-only):
  - Documentation endpoints
  - General data retrieval

## Configuration Tips

### Adjust Rate Limits:
Edit limits in `app/core/rate_limit.py`:
```python
RATE_LIMIT_AUTH = "20/minute"  # Change as needed
RATE_LIMIT_DATA_OPS = "30/minute"
RATE_LIMIT_STANDARD = "100/minute"
```

### Time Formats:
- `"20/minute"` - 20 requests per minute
- `"20/hour"` - 20 requests per hour
- `"1000/day"` - 1000 requests per day

## Testing

Test rate limiting with curl:
```bash
# Make multiple requests in quick succession
for i in {1..25}; do curl http://localhost:8002/login/token; done

# Should receive 429 after 20th request
```

## References
- [slowapi Documentation](https://github.com/laurents/slowapi)
- [FastAPI Rate Limiting](https://fastapi.tiangolo.com/advanced/middleware/)
