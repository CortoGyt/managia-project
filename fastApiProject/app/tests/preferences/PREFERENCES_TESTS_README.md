## Preference Tests - Organization

The preference tests have been split into **5 focused test modules** for better organization and maintainability.

### Test Structure

| Module | Tests | Purpose |
|--------|-------|---------|
| `test_preferences_cache.py` | 4 | Redis cache operations |
| `test_preferences_crud.py` | 4 | MongoDB CRUD operations |
| `test_preferences_endpoints.py` | 6 | API endpoints (GET/PUT) |
| `test_preferences_factory.py` | 2 | Factory model validation |
| `test_preferences_integration.py` | 3 | End-to-end workflows |
| **TOTAL** | **19** | **All preference features** |

### Shared Fixtures (conftest.py)

All tests use shared fixtures from `conftest.py`:
- `mongo_access` - Direct MongoDB access
- `test_org_id` - Test organization ID
- `test_preference_doc` - Sample preference document
- `client` - TestClient for API calls
- `headers_superadmin` - SuperAdmin auth headers
- `formateur_headers` - Formateur auth headers

### Running Tests

Run all preference tests:
```bash
pytest app/tests/test_preferences*.py -v
```

Run specific test module:
```bash
pytest app/tests/test_preferences_cache.py -v
pytest app/tests/test_preferences_endpoints.py -v
```

Run CI tests:
```bash
pytest app/tests
```

### Organization Benefits

1. **Separation of Concerns** - Each module focuses on one component
2. **Faster Test Isolation** - Cache tests don't create DB entries
3. **Better Debugging** - Clear which layer has issues
4. **Easier Maintenance** - Locate related tests quickly
5. **Scalability** - Easy to add new test modules later

### Old Test File

The original monolithic `test_preferences.py` has been archived as `.test_preferences_old.bak` for reference.
