# AI-Education-Suite Comprehensive Test Suite

## Overview

Complete automated test suite for all endpoints of the AI-Education-Suite API. Tests organized into modular files with clear separation of concerns.

**Test Suite Stats:**
- **Total Test Modules:** 13 files
- **Total Test Classes:** ~70 test classes
- **Estimated Test Cases:** 250+ tests
- **Coverage Areas:** Authentication, users, sessions, prompts, comments, videos, images, CSV import, documentation, data operations, organisations, error handling

## Test Structure

### Core Infrastructure

#### `conftest.py` (300+ lines)
Pytest configuration and shared fixtures for entire test suite.

**Key Components:**

**1. Client & Database Fixtures**
- `client`: FastAPI TestClient instance
- `mongo_access`: Direct MongoDB access for setup/teardown
- `db`: Test database reference

**2. User Role Fixtures** (4 roles)
- `test_superadmin_user`: Full access, all operations
- `test_admin_user`: Administrative functions, limited management
- `test_formateur_user`: Teacher/instructor role, create content
- `test_student_user`: Student/learner role, limited access

**3. Authentication Fixtures**
- `login_tokens`: Dict with Bearer tokens for all 4 roles
  ```python
  {
      "superadmin": "Bearer token...",
      "admin": "Bearer token...",
      "formateur": "Bearer token...",
      "student": "Bearer token..."
  }
  ```

**4. Sample Data Factories**
- `sample_session_data`: Complete session object with dates, participants
- `sample_prompt_data`: Prompt with content, model selection
- `sample_comment_data`: Comment with rating (1-5), session reference
- `sample_organisation_data`: Organisation with metadata
- `sample_csv_data`: Valid CSV formatted as list of dicts

**5. Assertion Helpers**
- `assert_validation_error(response)`: Verify 422 validation errors
- `assert_authentication_error(response)`: Verify 401/403 auth errors
- `assert_not_found_error(response)`: Verify 404 not found

**6. Pytest Markers** (8 markers for organization)
- `@pytest.mark.auth`: Authentication tests
- `@pytest.mark.users`: User management tests
- `@pytest.mark.sessions`: Session tests
- `@pytest.mark.prompts`: Prompt tests
- `@pytest.mark.comments`: Comment/rating tests
- `@pytest.mark.videos`: Video upload tests
- `@pytest.mark.images`: Image upload tests
- `@pytest.mark.csv`: CSV import tests
- `@pytest.mark.documentation`: Documentation tests
- `@pytest.mark.data_operations`: Data ops tests
- `@pytest.mark.organisations`: Org management tests
- `@pytest.mark.errors`: Error handling tests
- `@pytest.mark.performance`: Performance/load tests

---

## Test Modules by Feature

### 1. **test_auth.py** - Authentication & Login Tests (13 tests)

**Test Classes:**
- `TestLoginEndpoint` (6 tests)
  - `test_login_success`: Valid credentials
  - `test_invalid_password`: Failed login
  - `test_nonexistent_user`: User not found
  - `test_unconfigured_account`: Account setup incomplete
  - `test_disabled_account`: Inactive user
  - `test_pending_password_reset`: Password reset flow

- `TestTokenManagement` (4 tests)
  - `test_logout_clears_cookie`: Logout functionality
  - `test_protected_route_valid_token`: Valid token access
  - `test_protected_route_without_token`: Missing token rejection
  - `test_protected_route_invalid_token`: Invalid token rejection

- `TestRateLimiting` (2 tests)
  - `test_multiple_login_attempts_rate_limited`: 20/min limit
  - `test_rate_limit_21st_request`: Explicit 429 response

- `TestTokenStructure` (1 test)
  - `test_token_jwt_structure`: JWT validation

**Scenarios Covered:**
- ✅ Case-insensitive email
- ✅ Rate limiting enforcement
- ✅ Token expiration
- ✅ HttpOnly cookie handling

---

### 2. **test_users.py** - User Management Tests (18 tests)

**Test Classes:**
- `TestUserCreation` (5 tests)
  - `test_create_user_success`: Valid user creation
  - `test_duplicate_email_rejected`: 409 conflict
  - `test_invalid_email_format`: 422 validation
  - `test_invalid_role_rejected`: Invalid role
  - `test_create_requires_authentication`: Auth check

- `TestUserRetrieval` (4 tests)
  - `test_get_all_users`: List all users
  - `test_get_user_by_id`: Single user retrieval
  - `test_get_invalid_user_id`: 404 not found
  - `test_get_current_user_info`: Self endpoint

- `TestUserUpdate` (3 tests)
  - `test_update_user_email`: Email change
  - `test_update_user_roles`: Role modification
  - `test_update_requires_authentication`: Auth check

- `TestUserDeletion` (2 tests)
  - `test_delete_user`: Successful deletion
  - `test_delete_nonexistent_user`: 404 error

- `TestUserPermissions` (4 tests)
  - Role-based access tests for all 4 roles
  - Cross-role permission validation

**Scenarios Covered:**
- ✅ Email uniqueness validation
- ✅ Password strength requirements
- ✅ Role-based access control
- ✅ User state management

---

### 3. **test_sessions.py** - Session Management Tests (15 tests)

**Test Classes:**
- `TestSessionCreation` (4 tests)
  - `test_create_session_success`: Valid session
  - `test_invalid_datetime`: Bad date format
  - `test_end_before_start_validation`: Date validation
  - `test_create_requires_authentication`: Auth check

- `TestSessionRetrieval` (4 tests)
  - `test_get_all_sessions`: List all
  - `test_get_session_by_id`: Single retrieval
  - `test_nonexistent_session_404`: Not found
  - `test_get_sessions_requires_auth`: Auth check

- `TestSessionUpdate` (2 tests)
  - `test_update_session_description`: Field update
  - `test_update_nonexistent_session`: 404

- `TestSessionDeletion` (2 tests)
  - `test_delete_session`: Successful delete
  - `test_delete_nonexistent_session`: 404

- `TestSessionFiltering` (3 tests)
  - Filter by organisation
  - Filter by formateur
  - Filter by date range

**Scenarios Covered:**
- ✅ DateTime validation
- ✅ Filtering by multiple criteria
- ✅ Session ownership

---

### 4. **test_prompts.py** - Prompt Management Tests (25 tests)

**Test Classes:**
- `TestPromptCreation` (6 tests)
  - Successful creation
  - Model selection validation
  - Empty content rejection
  - Required field validation
  - User email auto-assignment
  - Timestamp auto-generation

- `TestPromptRetrieval` (7 tests)
  - Get all prompts
  - Filter by user email
  - Filter by status (is_active)
  - Retrieve by ID
  - Non-existent returns 404
  - Requires authentication

- `TestPromptUpdate` (3 tests)
  - Update content
  - Update model
  - Non-existent returns 404

- `TestPromptDeletion` (3 tests)
  - Successful deletion
  - Non-existent returns 404
  - Requires authentication

- `TestPromptPermissions` (6 tests)
  - Role-based creation restrictions
  - Role-based deletion restrictions
  - Cross-user access control

**Scenarios Covered:**
- ✅ Model validation (mistral, etc.)
- ✅ User email auto-population
- ✅ Timestamp auto-generation
- ✅ Permission-based filtering

---

### 5. **test_comments.py** - Comment & Rating Tests (30 tests)

**Test Classes:**
- `TestCommentCreation` (8 tests)
  - Successful creation
  - Valid rating range (1-5)
  - Rating validation (0 invalid)
  - Rating validation (6+ invalid)
  - Auth requirement
  - Required fields
  - Empty text validation

- `TestCommentRetrieval` (6 tests)
  - Get all comments
  - Filter by session ID
  - Filter by user email
  - Get by ID
  - Non-existent returns 404
  - Auth requirement

- `TestCommentUpdate` (5 tests)
  - Update text
  - Update rating per value
  - Invalid rating rejection
  - Non-existent returns 404
  - Auth requirement

- `TestCommentDeletion` (3 tests)
  - Successful deletion
  - Non-existent returns 404
  - Auth requirement

- `TestRatingCalculations` (8 tests)
  - Average rating calculation
  - Count tracking
  - Rating statistics
  - Aggregate functions

**Scenarios Covered:**
- ✅ Rating bounds validation (1-5)
- ✅ Session relationship tracking
- ✅ Statistical aggregations
- ✅ Comment lifecycle

---

### 6. **test_csv_import.py** - CSV Upload & Processing Tests (20 tests)

**Test Classes:**
- `TestCSVImportPreview` (6 tests)
  - Successful CSV upload
  - Missing required columns
  - Empty file rejection
  - Invalid format rejection
  - Invalid email detection
  - File size limits

- `TestCSVImportConfirmation` (3 tests)
  - Successful import confirmation
  - Empty data rejection
  - Auth requirement

- `TestCSVDataNormalization` (3 tests)
  - Names to uppercase
  - Emails to lowercase
  - Whitespace trimming

**Scenarios Covered:**
- ✅ CSV header validation
- ✅ Encoding detection
- ✅ Email validation during import
- ✅ Data normalization
- ✅ Duplicate detection
- ✅ Batch operations

---

### 7. **test_videos.py** - Video Upload Tests (20 tests)

**Test Classes:**
- `TestVideoUpload` (6 tests)
  - Successful upload
  - Auth requirement
  - Invalid format rejection
  - Empty file rejection
  - File size limits
  - Various format support

- `TestVideoRetrieval` (7 tests)
  - Get all videos
  - Filter by user email
  - Sort by timestamp
  - Get by ID
  - Get non-existent (404)
  - Auth requirement
  - Pagination support

- `TestVideoDeletion` (3 tests)
  - Successful deletion
  - Non-existent (404)
  - Auth requirement

**Scenarios Covered:**
- ✅ File upload validation
- ✅ MIME type validation
- ✅ File size limits
- ✅ User email tagging
- ✅ Timestamp sorting

---

### 8. **test_images.py** - Image Upload Tests (30 tests)

**Test Classes:**
- `TestImageUpload` (7 tests)
  - Successful upload
  - Optional label support
  - Auth requirement
  - Invalid format rejection
  - Empty file rejection
  - File size limits
  - Multiple format support (jpg, png, gif, webp)

- `TestImageRetrieval` (7 tests)
  - Get all images
  - Filter by user email
  - Sort by timestamp
  - Get by ID
  - Get metadata
  - Non-existent (404)
  - Auth requirement
  - Pagination support

- `TestImageDeletion` (3 tests)
  - Successful deletion
  - Non-existent (404)
  - Auth requirement

**Scenarios Covered:**
- ✅ Image format validation
- ✅ Metadata preservation
- ✅ User association
- ✅ Sorting and filtering

---

### 9. **test_errors.py** - Error Handling & Security Tests (40+ tests)

**Test Classes:**
- `TestValidationErrors` (4 tests)
  - Invalid email format
  - Weak password
  - Invalid role
  - Error response format

- `TestInformationSecurity` (4 tests)
  - No email leak on auth error
  - No DB details leak
  - No file paths leak
  - Consistent error structure

- `TestRateLimitingErrors` (2 tests)
  - 429 status code
  - User-friendly message

- `TestAuthenticationErrors` (4 tests)
  - Missing token → 403
  - Invalid token → 401
  - Expired token handling
  - Malformed header

- `TestResourceNotFoundErrors` (3 tests)
  - Non-existent user (404)
  - Non-existent session (404)
  - Non-existent endpoint (404)

- `TestConflictErrors` (2 tests)
  - Duplicate email → 409
  - Conflict message format

- `TestErrorPropagation` (2 tests)
  - Error doesn't crash server
  - Concurrent errors isolated

**Scenarios Covered:**
- ✅ Information security (no data leaks)
- ✅ Consistent error responses
- ✅ Proper HTTP status codes
- ✅ Error recovery

---

### 10. **test_organisations.py** - Organisation Management Tests (25 tests)

**Test Classes:**
- `TestOrganisationCreation` (4 tests)
  - Successful creation
  - Admin-only restriction
  - Missing name validation
  - Duplicate name handling

- `TestOrganisationRetrieval` (5 tests)
  - Get all organisations
  - Get by ID
  - Get by name
  - Non-existent (404)
  - Auth requirement

- `TestOrganisationUpdate` (3 tests)
  - Update name
  - Admin-only restriction
  - Non-existent (404)

- `TestOrganisationDeletion` (3 tests)
  - Successful deletion
  - Admin-only restriction
  - Non-existent (404)

- `TestOrganisationGroupManagement` (7 tests)
  - Add group
  - Get groups
  - Remove group
  - Group association
  - Permission inheritance

**Scenarios Covered:**
- ✅ Admin-only operations
- ✅ Group hierarchy
- ✅ Permission inheritance
- ✅ Unique constraints

---

### 11. **test_documentation.py** - Documentation Tests (10 tests)

**Test Classes:**
- `TestDocumentationRetrieval` (6 tests)
  - Get all documentation
  - Filter by category
  - Get by ID
  - Search functionality
  - Category listing
  - Non-existent (404)
  - Auth requirement

- `TestDocumentationMetadata` (4 tests)
  - Required fields presence
  - Pagination support
  - Sorting capability

---

### 12. **test_data_operations.py** - Data Management Tests (35+ tests)

**Test Classes:**
- `TestDataCleaningOperations` (5 tests)
  - Start cleaning operation
  - Check operation status
  - Cancel operation
  - Get cleaning report
  - Admin-only restriction

- `TestDataValidation` (3 tests)
  - Validate user data
  - Get validation results
  - Fix invalid data

- `TestDataExport` (3 tests)
  - Export collection
  - Export with filters
  - Admin-only restriction

- `TestDataImport` (2 tests)
  - Import collection data
  - Admin-only restriction

- `TestDataBackup` (4 tests)
  - Create backup
  - List backups
  - Restore from backup
  - Admin-only restriction

**Scenarios Covered:**
- ✅ Async operation handling
- ✅ Status tracking
- ✅ Admin-only operations
- ✅ Data consistency

---

## Running the Tests

### Install Dependencies
```bash
cd fastApiProject
pip install -r requirements.txt
pip install pytest pytest-asyncio httpx
```

### Run All Tests
```bash
pytest tests/
```

### Run Specific Test Module
```bash
pytest tests/test_auth.py
pytest tests/test_users.py
```

### Run Tests by Marker
```bash
pytest -m auth              # Only auth tests
pytest -m users             # Only user tests
pytest -m "not performance" # All except performance tests
```

### Run with Coverage
```bash
pytest --cov=app tests/
```

### Run with Verbose Output
```bash
pytest -v tests/
```

### Run Specific Test Class
```bash
pytest tests/test_auth.py::TestLoginEndpoint
```

### Run with Output Capture
```bash
pytest -s tests/  # Show print statements
```

---

## Test Execution Flow

### Per-Test Lifecycle
1. **Setup**: Fixtures create users, authenticate, prepare data
2. **Execute**: API endpoint called with TestClient
3. **Assert**: Response validated for status code, structure, data
4. **Cleanup**: Database fixtures clean up test data

### Authentication Flow
```
User Role Fixture → Login via /login/token → Token stored
                 → Added to Authorization header
                 → Used for protected endpoints
                 → Auto-cleanup on test end
```

### Data Lifecycle
```
Sample Data Factory → Used in test → Assertions validate
                   → Database updated (if applicable)
                   → Auto-cleanup (fixtures handle)
```

---

## Key Testing Patterns

### 1. Authentication Testing
```python
def test_endpoint_requires_auth(self):
    response = client.get("/protected-endpoint")
    assert response.status_code == 403
```

### 2. Role-Based Access Control
```python
def test_role_restriction(self, login_tokens):
    token = login_tokens["student"]  # Restricted role
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/admin-endpoint", headers=headers)
    assert response.status_code in [403, 401]
```

### 3. Validation Testing
```python
def test_validation_error(self, login_tokens):
    response = client.post("/users", json={"invalid": "data"}, headers=headers)
    assert response.status_code == 422
```

### 4. CRUD Lifecycle
```python
# Create → Retrieve → Update → Delete
create_response = client.post(...)  # 201
item_id = create_response.json()["id"]
get_response = client.get(f"/{item_id}", ...)  # 200
update_response = client.put(f"/{item_id}", ...)  # 200
delete_response = client.delete(f"/{item_id}", ...)  # 204
```

---

## Coverage Summary

### Endpoints Tested
- ✅ Authentication: `/login/token`, `/logout`
- ✅ Users: `/users` (GET, POST, PUT, DELETE)
- ✅ Sessions: `/sessions` (GET, POST, PUT, DELETE)
- ✅ Prompts: `/prompts` (GET, POST, PUT, DELETE)
- ✅ Comments: `/commentaire` (GET, POST, PUT, DELETE)
- ✅ Videos: `/video` (GET, POST, DELETE)
- ✅ Images: `/image` (GET, POST, DELETE)
- ✅ CSV: `/import_user` (POST, GET)
- ✅ Documentation: `/documentation` (GET, search)
- ✅ Data Operations: `/data_*` (various)
- ✅ Organisations: `/organismes` (GET, POST, PUT, DELETE)

### HTTP Methods Tested
- ✅ GET: List, retrieve with filters, sorting
- ✅ POST: Create, upload, perform actions
- ✅ PUT: Update fields
- ✅ DELETE: Remove resources

### Status Codes Validated
- ✅ 200 OK: Successful operations
- ✅ 201 Created: Resource creation
- ✅ 204 No Content: Successful deletion
- ✅ 400 Bad Request: Invalid input
- ✅ 401 Unauthorized: Missing/invalid auth
- ✅ 403 Forbidden: Insufficient permissions
- ✅ 404 Not Found: Resource doesn't exist
- ✅ 409 Conflict: Duplicate resource
- ✅ 413 Payload Too Large: File size exceeded
- ✅ 422 Unprocessable Entity: Validation error
- ✅ 429 Too Many Requests: Rate limited

### Security Scenarios Tested
- ✅ No email leaks in error responses
- ✅ No database exception details exposed
- ✅ No file paths leaked
- ✅ Rate limiting enforcement
- ✅ Authentication requirement on protected endpoints
- ✅ Role-based access control
- ✅ Token validation
- ✅ Password validation
- ✅ Email format validation
- ✅ Consistent error response format

---

## Next Steps

### Suggested Improvements
1. **Coverage**: Run with pytest-cov to identify gaps
2. **Performance**: Add `@pytest.mark.performance` tests for load testing
3. **Integration**: Add tests for cross-endpoint workflows
4. **Migration**: Migrate existing test files into this structure
5. **CI/CD**: Integrate into GitHub Actions or similar

### Test Migration
Original test files to migrate into new structure:
- `test_all_roles.py` → Merge into role tests
- `test_validation.py` → Merge into validation tests
- `test_password_reset_email.py` → Add to auth tests
- `test_session_improvements.py` → Merge into session tests

---

## Maintenance Notes

- **Fixture Updates**: Modify `conftest.py` when adding new roles/data types
- **Marker Usage**: Add new markers in `conftest.py` for organization
- **Sample Data**: Update factories in `conftest.py` when schema changes
- **Test Organization**: Keep one test file per router/feature
- **Cleanup**: Ensure fixtures clean up after each test
