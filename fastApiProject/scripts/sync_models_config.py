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
        print(f"models_config.json introuvable dans {JSON_PATH}")
        sys.exit(1)

    with open(JSON_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)

    db = MongoAccess()
    col = db.models_config_collection

    # Gérer le format tableau et le format objet avec la clé « models »
    models_list = []
    if isinstance(data, list):
        # Format tableau direct
        models_list = data
    elif isinstance(data, dict) and 'models' in data:
        # Format objet avec la clé « models »
        models_list = data['models']
    else:
        print("ERREUR: Structure JSON invalide. Attendu un tableau ou un dictionnaire avec la clé « models »")
        sys.exit(1)

    changes = 0
    for m in models_list:
        if not isinstance(m, dict):
            print(f'Ignorant l\'entrée non-dictionnaire: {m}')
            continue

        model_id = m.get('model_id') or m.get('model_path')
        if not model_id:
            print('Ignorant l\'entrée sans model_id')
            continue

        existing = col.find_one({'model_id': model_id})
        if existing:
            desired = bool(m.get('is_active', True))
            current = bool(existing.get('is_active', True))
            if desired != current:
                print(f"Serait à jour: {model_id}: is_active {current} -> {desired}")
                if not dry_run:
                    col.update_one({'model_id': model_id}, {'$set': {'is_active': desired}})
                changes += 1
        else:
            print(f"Aucun document existant pour {model_id}; ignoré (pas d'upsert)")

    print(f"Traité {len(models_list)} entrées, changements prévus: {changes}")

if __name__ == '__main__':
    dry = True
    if len(sys.argv) > 1 and sys.argv[1] in ('--apply', 'apply'):
        dry = False
    print('EXÉCUTION À SEC' if dry else 'MODE APPLICATION')
    main(dry_run=dry)
