# ID Standardization Guide (Option C Implementation)

## Overview
This project uses **Option C: ObjectId in DB, Strings in API** for consistent ID handling across the application.

- **MongoDB**: All IDs stored as `ObjectId` (organism_id, user_id, group_id, _id)
- **Python/FastAPI**: All code works with strings exclusively
- **Conversion**: Automatic at CRUD layer using `app.utils.id_utils`

## Why Option C?

| Aspect | ObjectId in DB | Strings in API | Benefit |
|--------|---|---|---|
| Database Native | ✅ | - | MongoDB's native type, optimized for queries |
| Type Safety | ✅ | - | Prevents invalid IDs, faster lookups |
| API Simplicity | - | ✅ | No manual conversion in endpoints |
| Data Passing | - | ✅ | Strings in headers/responses are universal |
| Clear Boundary | ✅ | ✅ | Database layer ≠ API layer |

## Implementation Details

### ID Conversion Layer (`app/utils/id_utils.py`)

Provides these utilities for consistent conversions:

```python
from app.utils.id_utils import to_object_id, ensure_string_id, serialize_doc

# When querying MongoDB (CRUD layer)
org_id_obj = to_object_id(org_id_str)  # string → ObjectId
result = db.organisations.find_one({"_id": org_id_obj})

# When returning data (automatic via models)
user_doc["id"] = ensure_string_id(user_doc.get("_id"))  # ObjectId → string
```

### CRUD Pattern

All CRUD operations follow this pattern:

```python
def get_preference(self, org_id: str) -> Optional[dict]:
    """Accept string ID from API"""
    try:
        org_id_obj = to_object_id(org_id)  # Convert to ObjectId for DB
        pref = self.db.find_one({"organism_id": org_id_obj})
        return self._serialize(pref)  # Converts ObjectIds back to strings
    except Exception as e:
        logger.error(f"Error: {e}")
        return None
```

### Pydantic Models

All response models use `alias="_id"` to convert ObjectId → string automatically:

```python
class User(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")  # ObjectId → string
    organism_id: str  # String field for API (DB stores as ObjectId)
    created_at: datetime
```

## Where IDs Are Used

| Collection | ID Fields | Type in DB | Type in API |
|-----------|-----------|-----------|-----------|
| users_db | _id | ObjectId | str |
| users_db | organism_id | ObjectId | str |
| users_db | group_id | ObjectId | str |
| organismes_db | _id | ObjectId | str |
| preference_db | _id | ObjectId | str |
| preference_db | organism_id | ObjectId | str |

## Testing with Option C

Tests create ObjectIds explicitly:

```python
from bson import ObjectId

# Create test org
result = mongo_access.organismes_collection.insert_one(org)
test_org_id_obj = result.inserted_id  # ObjectId
test_org_id_str = str(result.inserted_id)  # String for API

# Store preference with ObjectId
pref_doc = {
    "organism_id": test_org_id_obj,  # Store as ObjectId
    "allowed_models": ["mistral-small"],
}
mongo_access.preference_collection.insert_one(pref_doc)

# Pass string ID to API headers
headers = {"X-Organism-ID": test_org_id_str}
response = client.post("/endpoint", headers=headers)
```

## Middleware Integration

The `PreferenceMiddleware` receives string IDs from headers and middleware handles conversion:

```python
async def dispatch(self, request: Request, call_next):
    org_id = request.headers.get("X-Organism-ID")  # String from header

    # CRUD layer converts to ObjectId automatically
    allowed_models = await preferences_crud.get_allowed_models_for_org(org_id)

    request.state.allowed_models = allowed_models
    return await call_next(request)
```

## Migration Checklist

When adding new entities, follow this pattern:

- [ ] Store IDs as ObjectId in MongoDB
- [ ] Import `to_object_id, ensure_string_id` in CRUD
- [ ] Convert string → ObjectId when querying
- [ ] Use `alias="_id"` in Pydantic models
- [ ] Test with explicit ObjectId creation
- [ ] Document ID fields in model comments

## Benefits Achieved

✅ **Consistency**: All IDs follow the same pattern
✅ **Type Safety**: ObjectId validation prevents invalid lookups
✅ **Simplicity**: No string-ObjectId confusion in business logic
✅ **Clarity**: Clear boundary between API (strings) and DB (ObjectIds)
✅ **Performance**: Native MongoDB ObjectId is faster than strings

## Common Patterns

### Returning Multiple Records
```python
def list_users(self) -> List[dict]:
    users = list(self.db.find())
    return [self._serialize(u) for u in users]  # Serializes ObjectIds
```

### Querying by Multiple IDs
```python
def get_users_by_ids(self, user_ids: List[str]) -> List[dict]:
    user_id_objs = [to_object_id(uid) for uid in user_ids]
    users = list(self.db.find({"_id": {"$in": user_id_objs}}))
    return [self._serialize(u) for u in users]
```

### Cache Keys (Use Strings)
```python
cache_key = f"org:{org_id}"  # String, not ObjectId
```
