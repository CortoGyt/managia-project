# sync_models_config.py — README

Purpose
- Safe helper to sync `is_active` flags from `app/connector/models_config.json` into the MongoDB `models_config_db` collection.

Behavior
- By default the script runs in *dry-run* mode and prints planned updates (no DB writes).
- In `--apply` mode it updates only the `is_active` field on existing documents matched by `model_id`.
- The script does NOT insert new documents or delete anything.

Location
- Script: fastApiProject/scripts/sync_models_config.py
- Seed JSON: fastApiProject/app/connector/models_config.json

Usage (inside running `api` container)
```
# Dry-run (recommended first)
docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/sync_models_config.py

# Apply planned changes
docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/sync_models_config.py --apply
```

Usage (locally from repo root)
```
# with virtualenv activated and working directory at repo root
PYTHONPATH=./fastApiProject python fastApiProject/scripts/sync_models_config.py

# apply
PYTHONPATH=./fastApiProject python fastApiProject/scripts/sync_models_config.py --apply
```

Safety notes
- Always run the dry-run first to inspect planned changes.
- The script only updates `is_active` and only on documents that already exist in the DB.
- To back up the collection before applying changes:
```
docker exec -it mongodb mongosh --eval 'db.getSiblingDB("managia").models_config_db.find().toArray()' > models_config_backup.json
```

Troubleshooting
- If you see `ModuleNotFoundError: No module named 'app'`, run the script with `PYTHONPATH=/fastApiProject` (see examples above).
- If a model doesn't update after `--apply`, confirm the DB document's `model_id` matches the JSON `model_id` exactly.

Contact
- Created by automation — if you want changes (filter by `type`, upsert, or logging), ask and I can extend the script.
