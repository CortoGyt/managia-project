#!/usr/bin/env python3
import json
import os
import sys
from app.connector.connectorBDD import MongoAccess

# docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/sync_models_config.py --apply

ROOT = os.path.dirname(os.path.dirname(__file__))
JSON_PATH = os.path.join(ROOT, 'app', 'connector', 'models_config.json')

def main(dry_run=True):
    if not os.path.exists(JSON_PATH):
        print(f"models_config.json not found at {JSON_PATH}")
        sys.exit(1)

    with open(JSON_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)

    db = MongoAccess()
    col = db.models_config_collection

    changes = 0
    for m in data:
        model_id = m.get('model_id') or m.get('model_path')
        if not model_id:
            print('Skipping entry with no model_id')
            continue

        existing = col.find_one({'model_id': model_id})
        if existing:
            desired = bool(m.get('is_active', True))
            current = bool(existing.get('is_active', True))
            if desired != current:
                print(f"Would update: {model_id}: is_active {current} -> {desired}")
                if not dry_run:
                    col.update_one({'model_id': model_id}, {'$set': {'is_active': desired}})
                changes += 1
        else:
            print(f"No existing doc for {model_id}; skipping (no upsert)")

    print(f"Processed {len(data)} entries, changes planned: {changes}")

if __name__ == '__main__':
    dry = True
    if len(sys.argv) > 1 and sys.argv[1] in ('--apply', 'apply'):
        dry = False
    print('DRY RUN' if dry else 'APPLY MODE')
    main(dry_run=dry)
