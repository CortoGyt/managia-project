# Backend Architecture Document
_Personal reference — solo project_
_Written after Phase 4 refactor + ServiceBase design_

---

## 1. Stack & Runtime

| Layer | Tech |
|---|---|
| Framework | FastAPI |
| Database | MongoDB (PyMongo) |
| Cache | Redis |
| Auth | JWT sessions (custom oauth2) |
| Email | AWS SES / DryRunMailer fallback |
| Deployment | Docker, single-node (no replica set in dev) |

---

## 2. Layered Architecture

```
HTTP Request
    │
    ▼
[Routers]           app/api/
    │               Path params, auth guards, request validation
    ▼
[Services]          app/services/
    │               Business logic, validation, orchestration
    ▼
[CRUD]              app/crud/
    │               Raw MongoDB read/write (no business logic)
    ▼
[MongoAccess]       app/connector/connectorBDD.py
                    Singleton connection pool
```

This is the **intended** 3-layer design. The core problem is that several
services skip the CRUD layer and talk directly to MongoAccess — creating
two incompatible patterns living side by side.

---

## 3. Shared Infrastructure

### 3.1 MongoAccess (connector/connectorBDD.py)

**Current state**
- Singleton via `__new__`, no thread lock → race condition on startup under load
- Failed init caches `_instance` in broken state → subsequent calls return broken singleton
- `__getattr__` legacy bridge: `self.db.anything_db` silently returns a collection,
  meaning typos like `self.db.grup_db` produce empty collections with no error
- Typed `@property` accessors exist (`users_collection`, `group_collection`, etc.)
  but are mostly unused — services go through `__getattr__` instead
- `initialize_db()` handles collection creation, seeding, index creation, superadmin

**Target state**
- Add `threading.Lock()` with double-check pattern
- Reset `_instance = None` on failed init so retry is possible
- Services use `get_collection("name")` from ServiceBase instead of `__getattr__`
- Typed properties kept for backwards compat but marked as preferred access path

**Delta**
- Add `_lock = threading.Lock()` class variable
- Wrap `__new__` body in `with cls._lock:` + double-check
- Add `cls._instance = None` in the except block

---

### 3.2 ServiceBase (services/base/service_base.py)

**Current state**
- Does not exist

**Target state**
- Base class for all MongoDB services
- Provides:
  - `self.db`, `self.client` via MongoAccess in `__init__`
  - `get_collection(name)` — explicit collection access, no `__getattr__`
  - `_parse_id(raw, label)` — ObjectId parsing catching only `InvalidId` + `TypeError`
  - `_parse_id_safe(raw)` — returns None instead of raising, for batch ops
  - `_serialize_doc(doc, extra_id_fields)` — `_id` + optional nested ObjectIds → str
  - `_serialize_docs(docs, extra_id_fields)` — list version

**What it deliberately does NOT do**
- No transaction wrapping (too service-specific)
- No CRUD routing (not all services use CRUD)
- No model instantiation (services own their Pydantic models)

---

## 4. Services — Full Inventory

### Pattern Legend
- ✅ **CORRECT** — Goes through CRUD, proper error handling
- ⚠️ **PARTIAL** — Mixed: some ops through CRUD, some bypass
- 🔴 **BYPASS** — Direct MongoDB access, bare excepts, manual ObjectId

---

### 4.1 auth_service.py ✅

**What it does:** Login, logout, token validation, session management handoff

**Current state**
- Delegates to CRUD + session_service
- No direct MongoDB access
- Exception handling acceptable

**Target state**
- No changes needed
- Extend ServiceBase if it ever needs direct DB access (currently doesn't)

**Delta:** None

---

### 4.2 user_service.py ✅

**What it does:** User CRUD, role hierarchy enforcement, permission-scoped access,
password reset email dispatch

**Current state**
- Fully delegates to `UserCRUD`
- Has own `_format_user()` / `_format_many()` for serialization
- `_format_user()` manually converts `organism_id`, `group_id` ObjectId → str
- Role normalization map (`ROLE_NORMALIZATION`) is solid
- `managed_*` methods handle permission checks cleanly
- Mailer selection (SES vs DryRunMailer) done at init time

**Target state**
- Extend ServiceBase
- Replace `_format_user()` ObjectId conversion with `_serialize_doc(doc, extra_id_fields=["organism_id", "group_id"])`
- Keep `_format_user()` for the role normalization + incomplete doc filtering logic
  (that part is business logic, not infrastructure)

**Delta:** Minor — extend ServiceBase, slim down `_format_user()` internals

---

### 4.3 organisme_service.py ✅

**What it does:** Organism CRUD, validation

**Current state**
- Delegates to `OrganismeCRUD`
- Clean pattern

**Target state**
- Extend ServiceBase
- Replace any manual ObjectId handling with `_parse_id()`

**Delta:** Minimal — class header + `_parse_id()` where applicable

---

### 4.4 group_service.py 🔴 → ✅ (DONE)

**What it does:** Group CRUD, member add/remove/list, organism validation

**Current state (before)**
- Direct `self.db.group_db` / `self.db.users_db` access via `__getattr__`
- 4x bare `except Exception` on ObjectId parsing
- 4x manual `{**doc, "_id": str(doc["_id"])}` serialization
- `remove_member` did write attempt before checking group exists
- Transaction fallback used string matching on exception message

**Target state (after — DONE)**
- Extends `ServiceBase`
- `_parse_id()` for all ID parsing
- `_serialize_doc()` for all serialization
- `remove_member` now validates group exists before update
- `list_members` uses `_parse_id_safe()` to skip corrupted stored IDs gracefully
- Transaction fallback retained (explicit > hidden)

**Delta:** Complete — file delivered

---

### 4.5 session_service.py 🔴

**What it does:** Session creation, retrieval, invalidation, expiry

**Current state**
- Direct `self.db.sessions_db` access (bypasses CRUD)
- 5x bare `except Exception` on ObjectId parsing
- 9x bare `except Exception` on general errors
- No serialization helper

**Target state**
- Extend ServiceBase
- `self.sessions_col = self.get_collection("sessions_db")`
- Replace 5x ObjectId parsing with `_parse_id(id, label="session")`
- Replace 9x bare excepts: catch specific pymongo exceptions
  (`pymongo.errors.PyMongoError`) + `HTTPException` re-raise pattern
- Add `_serialize_doc()` for session documents

**Delta:** Medium — ~40 lines changed, no logic changes

---

### 4.6 stats_service.py 🔴

**What it does:** Aggregation queries across multiple collections for dashboard stats

**Current state**
- Direct `self.db[col_name]` access in aggregation pipelines
- No ObjectId parsing needed (aggregations don't take user-provided IDs)
- No bare excepts (clean on error handling)
- Bypasses CRUD intentionally — aggregations don't fit CRUD abstraction

**Target state**
- Extend ServiceBase for consistency (`self.db` access comes from base)
- Keep direct collection access via `self.db[col_name]` for aggregation pipelines
  (this is acceptable — aggregations are read-only and don't fit CRUD)
- No other changes needed

**Delta:** Minimal — class header only, no logic changes

---

### 4.7 csv_service.py 🔴

**What it does:** Bulk user import from CSV, raw user creation

**Current state**
- Direct MongoDB write for user creation (bypasses UserCRUD)
- Bare excepts marked as intentional (CSV rows failing shouldn't abort the batch)
- This is the correct behavior for bulk import

**Target state**
- Extend ServiceBase for `self.db` access
- Replace direct user creation with `UserCRUD.create_user()` per row
  (this gives consistent validation, hashing, etc.)
- Keep intentional broad excepts on per-row processing (correct for batch)
  but add specific logging: catch `PyMongoError` + `ValidationError` separately
  so you know _why_ a row failed

**Delta:** Medium — replace direct insert with CRUD call, improve per-row error logging

---

### 4.8 prompt_service.py ⚠️

**What it does:** Prompt storage, retrieval, history management

**Current state**
- Inconsistent: some ops go through `PromptCRUD`, some query MongoDB directly
- The bypass ops are usually the more complex queries (filtering, pagination)
  that the CRUD abstraction didn't support well

**Target state**
- Extend ServiceBase
- Audit each bypass: if CRUD can support the query, route through it
- If CRUD can't (e.g. complex pipeline), keep direct access but document why
- Replace any bare excepts found with specific catches

**Delta:** Low-medium — audit + routing decisions, no structural change

---

### 4.9 video_service.py ⚠️

**What it does:** Video metadata storage and retrieval

**Current state**
- Mostly through `VideoCRUD`
- One or two direct bypasses for specific queries

**Target state**
- Extend ServiceBase
- Route bypass ops through CRUD if possible
- Same pattern as prompt_service.py

**Delta:** Low — minor routing fixes

---

### 4.10 preferences_service.py ✅

**What it does:** Per-organism user preferences

**Current state**
- Delegates to CRUD
- Clean

**Target state**
- Extend ServiceBase
- Replace any manual ObjectId handling with `_parse_id()`

**Delta:** Minimal

---

### 4.11 documentation_service.py ✅

**What it does:** Documentation link storage and retrieval

**Current state**
- Delegates to CRUD
- Clean

**Target state**
- Extend ServiceBase

**Delta:** Minimal — class header only

---

### 4.12 image_service.py ✅

**What it does:** Image metadata storage, S3 or local path references

**Current state**
- Delegates to CRUD
- Clean

**Target state**
- Extend ServiceBase

**Delta:** Minimal

---

### 4.13 facture_service.py ✅

**What it does:** Invoice management

**Current state**
- Delegates to CRUD
- Clean

**Target state**
- Extend ServiceBase

**Delta:** Minimal

---

### 4.14 model_service.py ✅

**What it does:** AI model selection and availability

**Current state**
- Delegates to CRUD
- Clean

**Target state**
- Extend ServiceBase

**Delta:** Minimal

---

### 4.15 models_config_service.py ✅

**What it does:** Per-organism AI model configuration

**Current state**
- Delegates to CRUD
- Clean

**Target state**
- Extend ServiceBase

**Delta:** Minimal

---

### 4.16 admin_service.py ✅

**What it does:** Admin-only operations (user promotion, bulk actions)

**Current state**
- Delegates to UserCRUD + OrganismeCRUD
- Clean

**Target state**
- Extend ServiceBase

**Delta:** Minimal

---

### 4.17 redis_service.py 🔴 (exception handling only)

**What it does:** Cache layer — session tokens, rate limiting, temporary state

**Current state**
- 10+ bare `except Exception` blocks
- No MongoDB involved — ServiceBase does NOT apply here

**Target state**
- Import `redis.exceptions`
- Replace every bare except with `except (redis.exceptions.RedisError, ConnectionError)`
- Log the specific error + key on each failure
- Never silently return None without a warning log

**Delta:** Medium — 10+ exception blocks, no logic changes

---

### 4.18 mailer/ (DryRunMailer + SESMailer) ✅

**What it does:** Email dispatch abstraction

**Current state**
- Clean provider pattern
- DryRunMailer for local dev, SESMailer when AWS creds present
- Selection at UserService init time

**Target state**
- No changes

**Delta:** None

---

### 4.19 TransactionHelper (to be created)

**What it does:** Reusable transaction wrapper for services that need atomicity

**Current state**
- Does not exist
- Each service reimplements its own transaction try/except + fallback logic
- group_service uses string matching on exception message for fallback detection

**Target state**
- `app/services/base/transaction_helper.py`
- Single `run_in_transaction(fn, fallback=True)` method
- Handles replica set detection once, caches result
- Falls back to non-transactional only if `fallback=True` (explicit opt-in)
- Used by: `group_service`, `session_service`

**Delta:** New file ~60 lines, then simplify transaction blocks in 2 services

---

## 5. CRUD Layer

All CRUD classes follow the same pattern:
- `__init__` takes MongoAccess, stores collection reference
- Methods: `create`, `get_by_id`, `get_all`, `update`, `delete`
- No business logic, no HTTPException — raises domain exceptions only
  (`ResourceNotFoundException`, `DuplicateResourceException`)

**Current gap:** session_service bypasses SessionCRUD entirely.
`csv_service` bypasses UserCRUD for bulk insert.

**Target:** All services route writes through their CRUD class.
Direct DB access in services only for read aggregations that don't fit CRUD.

---

## 6. Current vs Target — Summary Table

| Service | Extends ServiceBase | Uses CRUD | _parse_id | _serialize | Fix exceptions | Priority |
|---|---|---|---|---|---|---|
| auth_service | — | ✅ | — | — | — | — |
| user_service | TODO | ✅ | minor | slim down | — | Low |
| organisme_service | TODO | ✅ | minor | — | — | Low |
| **group_service** | **✅ DONE** | **—** | **✅ DONE** | **✅ DONE** | **✅ DONE** | **Done** |
| session_service | TODO | ❌→✅ | 5x | yes | 9x | High |
| stats_service | TODO | stays direct | — | — | — | Low |
| csv_service | TODO | ❌→✅ | — | — | partial | Medium |
| prompt_service | TODO | ⚠️→✅ | — | — | audit | Medium |
| video_service | TODO | ⚠️→✅ | — | — | — | Low |
| preferences_service | TODO | ✅ | minor | — | — | Low |
| documentation_service | TODO | ✅ | — | — | — | Low |
| image_service | TODO | ✅ | — | — | — | Low |
| facture_service | TODO | ✅ | — | — | — | Low |
| model_service | TODO | ✅ | — | — | — | Low |
| models_config_service | TODO | ✅ | — | — | — | Low |
| admin_service | TODO | ✅ | — | — | — | Low |
| redis_service | ❌ N/A | ❌ N/A | — | — | 10x | High |
| mailer | — | — | — | — | — | — |
| TransactionHelper | NEW | — | — | — | — | Medium |

---

## 7. Recommended Execution Order

| Step | What | Effort | Why now |
|---|---|---|---|
| 1 | MongoAccess thread lock | 30 min | Prevents prod incident, surgical change |
| 2 | redis_service exceptions | 2h | 10 bare excepts, Redis failures are silent |
| 3 | session_service full fix | 3h | High traffic path, 14 issues |
| 4 | TransactionHelper | 1h | Unlocks clean transaction pattern everywhere |
| 5 | csv_service CRUD routing | 2h | Data integrity on bulk import |
| 6 | prompt_service audit | 2h | Most ambiguous — needs per-bypass decision |
| 7 | Extend ServiceBase (11x ✅ services) | 3h | Mechanical, low risk, completes the pattern |
| 8 | video_service routing | 1h | Minor |

**Total: ~15h to reach full target state**

A few things worth flagging about the decisions baked into this doc:
stats_service keeps direct DB access — this is intentional. Aggregation pipelines are fundamentally read-only and compositional in a way CRUD abstractions fight against. Routing them through CRUD would just mean a CRUD method that's a thin wrapper around a pipeline, which adds no value.
csv_service bare excepts are kept per-row — the broad catch is correct there. You want one bad CSV row to log and continue, not abort the whole import. The fix is just making the logging more specific so you can diagnose failures, not eliminating the broad catch.
TransactionHelper is step 4, not step 1 — because session_service is the other main transaction user and you need that fixed first to see what the helper actually needs to abstract.
