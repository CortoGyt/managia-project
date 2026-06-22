# Phase 4: Priority Tasks

## BLOCKING: Exception Specificity Audit

**Ticket ID**: PHASE4-001  
**Created**: 2026-06-22  
**Status**: OPEN  
**Priority**: CRITICAL  

### Description

151 bare `except Exception` catches remaining across codebase.

### Impact

Silent exception swallowing leads to undebuggable production incidents. Must be addressed before significant production load.

### Priority Files

- `fastApiProject/app/services/models_config_service.py` (7+ bare catches)
- `fastApiProject/app/services/group_service.py` (10+ bare catches)
- Transaction paths across all services

### Work Pattern

Replace generic `except Exception as e:` with specific exception types:
- Add `import` statements for specific exception classes
- Catch targeted types (e.g., `IOError`, `json.JSONDecodeError`, `PyMongoError`)
- Add unit tests per exception path to verify catch blocks fire correctly
- Log specific exception details for debugging

### Example (models_config_service.py)

**Before:**
```python
except Exception as e:
    logger.error(f"Config load failed: {e}")
    return None
```

**After:**
```python
except (FileNotFoundError, json.JSONDecodeError, PermissionError) as e:
    logger.error(f"Config load failed: {type(e).__name__}: {e}")
    return None
except Exception as e:  # Unexpected - surface it
    logger.critical(f"Unexpected error loading config: {type(e).__name__}: {e}")
    raise
```

### Acceptance Criteria

- [ ] All `except Exception` in models_config_service.py converted to specific types
- [ ] All `except Exception` in group_service.py converted to specific types  
- [ ] Transaction/fallback paths reviewed for silent swallowing
- [ ] Unit tests added covering each exception type path
- [ ] Grep shows 0 bare `except Exception` in production code (logs/tests excluded)
- [ ] Code review completed
- [ ] Tests passing

### Estimated Effort

5-8 hours

### Blocking Condition

Must be completed before system handles significant production user load.

### Notes

- Phase 2 redis_service properly uses specific `except (redis.exceptions.RedisError, ConnectionError)`
- Pattern is documented and tested - Phase 4 should follow same approach
- This is NOT a regression; it's scheduled technical debt from Phase 3 review
