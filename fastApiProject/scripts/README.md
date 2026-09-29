# sync_models_config.py - README

Objectif
- Assistant sûr pour synchroniser les indicateurs `is_active` de `app/connector/models_config.json` dans la collection MongoDB `models_config_db`.

Comportement
- Par défaut, le script s'exécute en mode *exécution simulée* et affiche les mises à jour prévues (pas d'écritures DB).
- En mode `--apply`, il met à jour uniquement le champ `is_active` sur les documents existants correspondant à `model_id`.
- Le script n'insère pas de nouveaux documents ni ne supprime rien.

Emplacement
- Script: fastApiProject/scripts/sync_models_config.py
- JSON de seed: fastApiProject/app/connector/models_config.json

Utilisation (à l'intérieur du conteneur `api` en cours d'exécution)
```
# Exécution simulée (recommandé en premier)
docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/sync_models_config.py

# Appliquer les modifications prévues
docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/sync_models_config.py --apply
```

Utilisation (localement depuis la racine du repo)
```
# avec virtualenv activé et répertoire de travail à la racine du repo
PYTHONPATH=./fastApiProject python fastApiProject/scripts/sync_models_config.py

# appliquer
PYTHONPATH=./fastApiProject python fastApiProject/scripts/sync_models_config.py --apply
```

Remarques de sécurité
- Exécutez toujours l'exécution simulée en premier pour inspecter les modifications prévues.
- Le script met uniquement à jour `is_active` et uniquement sur les documents qui existent déjà dans la DB.
- Pour sauvegarder la collection avant d'appliquer les modifications:
```
docker exec -it mongodb mongosh --eval 'db.getSiblingDB("managia").models_config_db.find().toArray()' > models_config_backup.json
```

Dépannage
- Si vous voyez `ModuleNotFoundError: No module named 'app'`, exécutez le script avec `PYTHONPATH=/fastApiProject` (voir les exemples ci-dessus).
- Si un modèle ne se met pas à jour après `--apply`, confirmez que le `model_id` du document DB correspond exactement au `model_id` du JSON.

Contact
- Créé par automation - si vous voulez des modifications (filtrer par `type`, upsert ou journalisation), demandez et je peux étendre le script.
