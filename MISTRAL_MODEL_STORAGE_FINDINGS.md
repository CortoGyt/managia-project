# Mistral Model Storage - Complete Findings

## Summary
This document explains how Mistral models are stored, referenced, and used throughout the codebase, including all database values and API transformations.

---

## 1. Model Configuration in MongoDB

### Source: `models_config.json`
The primary configuration is stored as a MongoDB document in the `models_config_db` collection:

```json
{
    "model_id": "mistral-small",
    "model_path": "small",
    "provider": "mistral",
    "type": "text",
    "display_name": "Mistral Small",
    "description": "Mistral's compact and efficient text model",
    "endpoint": "https://api.edenai.run/v2/text/generation/",
    "is_active": true,
    "created_at": "2026-03-13T00:00:00Z"
}
```

### Key Fields for Mistral:
- **`model_id`**: `"mistral-small"` - The unique identifier used throughout the application
- **`model_path`**: `"small"` - The technical name sent to EdenAI API in the settings field
- **`provider`**: `"mistral"` - The provider identifier
- **`display_name`**: `"Mistral Small"` - User-friendly display name
- **`endpoint`**: `"https://api.edenai.run/v2/text/generation/"` - EdenAI's text generation endpoint

---

## 2. How Mistral Model Values Are Used

### 2.1 In Database Documents (prompt_db, image_db, video_db)
When a user generates content using mistral, the value stored in MongoDB is:

```json
{
    "user_email": "user@example.com",
    "user_prompt": "...",
    "generated_response": "...",
    "modelused": "mistral-small",   // ← This is the model_id value
    "page": "conversation",
    "tokens_in": 150,
    "tokens_out": 200,
    "cost": 0.002,
    "created_at": "2026-03-13T10:30:00Z"
}
```

**Note**: The `modelused` field always contains the **`model_id`** value (`"mistral-small"`), NOT the `model_path` value.

### 2.2 In EdenAI API Payload
When the request is sent to EdenAI, the payload uses the `model_path` value:

```python
# From: app/factory/domain/models/text.py
payload = {
    "providers": "mistral",                    # provider
    "text": "user prompt text",
    "settings": {
        "mistral": "small"                     # ← model_path value
    },
    "max_tokens": 500,
    "temperature": 0.7,
    "fallback_providers": ""
}
```

### 2.3 In Frontend API Responses
The model is returned to the frontend as:

```json
{
    "model_id": "mistral-small",
    "name": "Mistral Small",           // mapped from display_name
    "provider": "mistral",
    "model_path": "small",
    "type": "text",
    "endpoint": "https://api.edenai.run/v2/text/generation/",
    "is_active": true
}
```

---

## 3. Backward Compatibility Mapping

### Location: [app/crud/prompt_crud.py](app/crud/prompt_crud.py#L13-L14)

```python
MODEL_ID_MAPPING = {
    "mistral-small": ["mistral-small", "small"],
}
```

**Purpose**: Support queries that might use either the new `model_id` or old `model_path` values.

**Usage** in database queries (lines 105, 115):
```python
def get_prompts_by_user_model(self, email: str, model_id: str):
    """Filtre par modèle uniquement."""
    model_variants = MODEL_ID_MAPPING.get(model_id, [model_id])
    return list(self.db.find({
        "user_email": email,
        "modelused": {"$in": model_variants}    # ← Accepts both "mistral-small" and "small"
    }).sort("created_at", -1))
```

This means database queries can find records using either:
- `modelused: "mistral-small"` (current)
- `modelused: "small"` (legacy support)

---

## 4. All Mistral References in Codebase

### 4.1 Package Dependencies
[requirements.txt](fastApiProject/requirements.txt):
- `mistral_common` - Official tokenizer library
- `mistralai==1.1.0` - Official Mistral API client

### 4.2 Token Counting
[app/utilitaires/token_counter.py](fastApiProject/app/utilitaires/token_counter.py#L14-L21):
```python
def count_mistral(text: str, model_id: str) -> int:
    try:
        tokenizer = MistralTokenizer.v3()
        tokenized = tokenizer.encode_chat_completion_request(text)
        return len(tokenized.tokens)
    except:
        return len(tiktoken.get_encoding("cl100k_base").encode(text))
```

### 4.3 Provider Check
Token counting [routes by provider](fastApiProject/app/utilitaires/token_counter.py#L34):
```python
elif "mistral" in provider:
    return cls.count_mistral(text, model_id)
```

### 4.4 Environment Configuration
[.env.example](fastApiProject/.env.example#L5):
```
MISTRAL_API_KEY=""
```

### 4.5 Frontend Display
[landing-content.tsx](reactapp/components/landingmodule/landing-content.tsx#L61):
- "Chat GPT, Gemini, où encore Mistral" - marketing text

---

## 5. Model Instance Variables

### Location: [app/factory/domain/models/base.py](fastApiProject/app/factory/domain/models/base.py)

When a model instance is created, it has these attributes:

```python
# For mistral-small config:
model_instance.model = "mistral-small"      # from config["model_id"]
model_instance.model_path = "small"         # from config["model_path"]
model_instance.provider = "mistral"         # from config["provider"]
model_instance.endpoint = "https://api.edenai.run/v2/text/generation/"
model_instance.options = {...}
```

When storing to database: `model_instance.model_id` → **`"mistral-small"`**

---

## 6. Database Document Structure Summary

### What Gets Stored in Usage Collections

| Field | Value | Origin |
|-------|-------|--------|
| `modelused` | `"mistral-small"` | `model_instance.model_id` |
| `provider` | NOT stored | (Queried separately from models_config_db) |
| `model_path` | NOT stored | (Queried separately from models_config_db) |

### Query Pattern for Historical Data

When searching for mistral usage, queries can use:
```python
db.find({"modelused": {"$in": ["mistral-small", "small"]}})
```

This supports both:
1. **Current format**: `"mistral-small"` (model_id)
2. **Legacy format**: `"small"` (old model_path value)

---

## 7. Configuration Loading

### Location: [app/connector/connectorBDD.py](fastApiProject/app/connector/connectorBDD.py#L144-L150)

On startup, models are loaded from `models_config.json`:

```python
def populate_models_config_collection(self):
    """Insère les configurations des modèles dans la collection 'models_config_db'."""
    json_path = os.path.join(os.path.dirname(__file__), 'models_config.json')
    with open(json_path) as file:
        models_config = json.load(file)
    self.models_config_collection.insert_many(models_config)
```

This happens once during database initialization if the collection doesn't exist.

---

## 8. Retrieval by Model ID

### Factory Pattern
[app/factory/infrastructure/mongo_config_repository.py](fastApiProject/app/factory/infrastructure/mongo_config_repository.py#L17-L32):

```python
async def get_by_id(self, model_id: str) -> Optional[Dict[str, Any]]:
    """Récupère une config par son ID technique (model_id) ou son _id MongoDB."""
    query = {"is_active": True}
    
    if bson.ObjectId.is_valid(model_id):
        query["$or"] = [{"model_id": model_id}, {"_id": bson.ObjectId(model_id)}]
    else:
        query["model_id"] = model_id  # ← Searches for model_id field

    config = self.collection.find_one(query)
    return self._format_config(config)
```

When requesting `"mistral-small"`:
- Queries: `{"model_id": "mistral-small", "is_active": True}`
- Returns the full config object with all fields

---

## 9. Where Mistral Model Names Can Appear

### In MongoDB:

1. **`models_config_db` collection** (source of truth):
   - `model_id`: `"mistral-small"`
   - `model_path`: `"small"`
   - `provider`: `"mistral"`

2. **`prompt_db` collection** (user prompts):
   - `modelused`: `"mistral-small"`

3. **`image_db` collection** (user images):
   - `modelused`: `"mistral-small"`

4. **`video_db` collection** (user videos):
   - `modelused`: `"mistral-small"`

5. **Legacy queries** (backward compatibility):
   - May search for `modelused: "small"` (old format)

---

## 10. Critical Points for Database Queries

✅ **Correct values to search for**:
- `model_id: "mistral-small"` in models_config_db
- `modelused: "mistral-small"` in prompt_db, image_db, video_db
- `modelused: "small"` (for backward compatibility)

⚠️ **What NOT to search for**:
- `model_id: "small"` - This won't work (model_path ≠ model_id)
- `provider: "mistral-small"` - Incorrect field value
- `modelused: "mistral"` - Too generic (only provider name)

---

## 11. API Endpoints Using Mistral

- **Text Generation**: POST `/prompts/` with `model_id: "mistral-small"`
- **List Models**: GET `/models/active/text` → returns mistral config
- **Historical Queries**: GET `/prompts/list_prompts_model?model_id=mistral-small`

---

## 12. Summary Table

| Context | Field | Value |
|---------|-------|-------|
| **Configuration (models_config_db)** | model_id | `"mistral-small"` |
| **Configuration (models_config_db)** | model_path | `"small"` |
| **Configuration (models_config_db)** | provider | `"mistral"` |
| **Usage Documents (prompt_db, etc)** | modelused | `"mistral-small"` |
| **EdenAI API Payload** | settings key | `"mistral"` |
| **EdenAI API Payload** | settings value | `"small"` |
| **Legacy Queries** | modelused | `"small"` (backward compat) |
| **Environment Variable** | KEY | `MISTRAL_API_KEY` |

---

## Files Modified/Relevant
- Configuration: [models_config.json](fastApiProject/app/connector/models_config.json)
- Backward Compatibility: [prompt_crud.py](fastApiProject/app/crud/prompt_crud.py#L13-L14)
- Factory: [mongo_config_repository.py](fastApiProject/app/factory/infrastructure/mongo_config_repository.py)
- Base Model: [base.py](fastApiProject/app/factory/domain/models/base.py)
- Token Counter: [token_counter.py](fastApiProject/app/utilitaires/token_counter.py)
- Database: [connectorBDD.py](fastApiProject/app/connector/connectorBDD.py)
