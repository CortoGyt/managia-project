# Technical Debt & Backlog

## Deprecation Warnings (V2 Migration)

### 1. FastAPI `on_event` → `lifespan` Migration
**Priority**: Low
**Timeline**: Before FastAPI 1.0 (stable release)
**Impact**: Non-breaking now; will become error in FastAPI v1.0+

**Current State**:
- [main.py](fastApiProject/main.py#L63) uses `@app.on_event("startup")` for ModelCRUD singleton initialization
- Produces: `DeprecationWarning: on_event is deprecated, use lifespan event handlers instead`

**Migration Path**:
```python
# Current (deprecated):
@app.on_event("startup")
async def startup_model_crud():
    app.state.model_crud = ModelCRUD()

# New (recommended):
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    app.state.model_crud = ModelCRUD()
    yield
    # shutdown (optional cleanup)

app = FastAPI(lifespan=lifespan)
```

**Effort**: ~30 minutes
**Testing**: Verify ModelCRUD singleton still initializes before any endpoint calls
**Risk**: Low (pure refactor, no behavior change)

---

### 2. Pydantic `json_encoders` → Custom Serializers Migration
**Priority**: Low
**Timeline**: Before Pydantic V3 (late 2025)
**Impact**: Non-breaking now; will become error in Pydantic V3

**Current State**:
- Some model classes use deprecated `json_encoders` config
- Produces: `PydanticDeprecatedSince20: json_encoders is deprecated. See https://docs.pydantic.dev/2.9/concepts/serialization/#custom-serializers`

**Migration Path**:
- Replace `json_encoders` dict with `field_serializer()` decorators
- Example:
  ```python
  # Old:
  class Config:
      json_encoders = {ObjectId: str}

  # New:
  from pydantic import field_serializer

  @field_serializer('_id')
  def serialize_id(self, value):
      return str(value) if isinstance(value, ObjectId) else value
  ```

**Affected Files**:
- Search codebase: `grep -r "json_encoders" fastApiProject/app/models/`

**Effort**: ~1-2 hours (depends on number of models with json_encoders)
**Testing**: Verify all model serialization still works in API responses
**Risk**: Low (serialization is already working, just syntax change)

---

## Completed Phases

### ✅ Phase 6A: CRUD Naming Consistency
- **Status**: Merged (Commit 17bf684)
- **Tests**: 25/25 PASSED
- **Changes**: Unified CRUD method naming across all service classes

### ✅ Phase 6B: Structured Audit Logging
- **Status**: Merged (5 commits, 9ed1ce8 final)
- **Tests**: 25/25 PASSED throughout
- **Audit Points**: 18 actions across 5 categories (auth, user_mgmt, organisme, csv, admin)
- **Format**: Standardized `[AUDIT] {ACTION} | Actor: {actor} | Target: {target} | Details: {dict} | Result: {result}`

### ✅ Phase 6C: ModelCRUD Singleton
- **Status**: Merged (Commit afb389b)
- **Tests**: 25/25 PASSED
- **Changes**: ModelCRUD instantiated once at startup, stored on app.state
- **Verification**: Zero per-request instantiations in API endpoints

### ✅ Phase 2 Regression Fixes
- **Status**: Merged (test fixes committed)
- **Tests**: 10/12 PASSED (2 skipped - replica set only)
- **Fixes**:
  - GroupService.create_group() API updated to use GroupCreate model
  - SessionService.create_session() updated to expect SessionCreate model
  - TransactionHelper tests now pass MongoDB client correctly

---

## Test Suite Status

**Overall**: 35/37 PASSING (94.6%)

| Suite | Count | Status |
|-------|-------|--------|
| Phase 2 Integration | 12 | 10 passed, 2 skipped |
| Phase 3 Endpoints | 21 | 21 passed |
| CSV Import Tests | 3 | 3 passed |
| **TOTAL** | **37** | **35 passed, 2 skipped** |

Skipped tests are expected (replica set availability dependent).

---

## Architecture Achievements

### From Initial State → Final State
- **Race Conditions**: Eliminated (MongoAccess singleton + thread-safe initialization)
- **Bare Exceptions**: 127 → 0 (all specific exception types)
- **Scattered MongoAccess**: Centralized in singleton + dependency injection
- **Endpoint Test Coverage**: 0 → 21 integration tests
- **Audit Trail**: Non-existent → 18 standardized actions across 5 categories
- **Validation**: Scattered → Centralized in PreferenceMiddleware + dependencies

### Layer Architecture
1. **API Layer**: 22 endpoint files with standardized error handling
2. **Service Layer**: Business logic with audit logging and transaction support
3. **CRUD Layer**: Database operations with transaction fallback
4. **Data Layer**: MongoDB with replica set support, graceful fallback

---

## Known Limitations

### Replica Set Dependency
- Some tests skip if MongoDB isn't configured as a replica set
- Graceful fallback implemented (services work without atomicity)
- Docker setup initializes single-node replica set automatically

### Transaction Fallback
- Without replica set, transactions are bypassed
- Operations complete non-atomically but successfully
- Not a limitation in production (AWS DocumentDB is always replica set)

---

## Future Enhancements (Post-Refactor)

1. **API Documentation**: Swagger/OpenAPI schema generation
2. **Rate Limiting**: Per-user/org request limits
3. **Caching**: Redis layer for frequently accessed data
4. **Search**: Full-text search on user/group/organisation names
5. **Webhooks**: Event-driven notifications for audit trail subscribers
6. **API Versioning**: Version endpoint contracts for breaking changes

---

## Review & Merge Checklist

Before merging to production:

- [x] All 35 tests passing (2 skipped as expected)
- [x] Audit logging verified across 5 categories
- [x] ModelCRUD singleton confirmed (zero per-request instantiation)
- [x] Phase 2 regressions fixed and verified
- [x] Git history clean with descriptive commits
- [x] Pre-commit validation passing (secrets, whitespace, EOF)
- [x] Deprecation warnings documented in backlog
- [x] Database safety rules enforced (no bare deleteMany)
- [ ] Production deployment validated
- [ ] Monitoring/alerting configured for audit trails
