# Guide de standardisation des identifiants

## Vue d’ensemble

Ce projet utilise une gestion standardisée des identifiants : les ObjectId sont utilisés en base de données et les chaînes de caractères sont utilisées dans l’API afin de garantir une gestion cohérente des identifiants dans toute l’application.

* MongoDB : tous les identifiants sont stockés sous forme d’ObjectId (organism_id, user_id, group_id, _id)
* Python/FastAPI : tout le code travaille exclusivement avec des chaînes de caractères
* Conversion : automatique au niveau de la couche CRUD grâce à app.utils.id_utils

## Principes de gestion des identifiants

| Aspect                      | ObjectId en BDD | Chaînes dans l’API | Avantage                                                                 |
| --------------------------- | --------------- | ------------------ | ------------------------------------------------------------------------ |
| Natif de la base de données | Oui             | -                  | Type natif de MongoDB, optimisé pour les requêtes                        |
| Sécurité des types          | Oui             | -                  | Empêche les identifiants invalides et permet des recherches plus rapides |
| Simplicité de l’API         | -               | Oui                | Aucune conversion manuelle dans les endpoints                            |
| Transmission des données    | -               | Oui                | Les chaînes dans les headers et les réponses sont universelles           |
| Séparation claire           | Oui             | Oui                | Séparation nette entre la couche base de données et la couche API        |

## Détails de l’implémentation

### Couche de conversion des identifiants (app/utils/id_utils.py)

Cette couche fournit les utilitaires suivants afin d’assurer des conversions cohérentes :

```python
from app.utils.id_utils import to_object_id, ensure_string_id, serialize_doc

# Lors d'une requête MongoDB (couche CRUD)
org_id_obj = to_object_id(org_id_str)  # string → ObjectId

result = db.organisations.find_one({"_id": org_id_obj})

# Lors du retour des données
user_doc["id"] = ensure_string_id(user_doc.get("_id"))  # ObjectId → string
```

### Modèle CRUD

Toutes les opérations CRUD suivent ce modèle :

```python
def obtenir_preference(self, org_id: str) -> Optional[dict]:
    """Accepte un identifiant sous forme de chaîne provenant de l'API"""
    try:
        org_id_obj = to_object_id(org_id)  # Conversion en ObjectId pour la BDD
        pref = self.db.find_one({"organism_id": org_id_obj})
        return self._serialiser(pref)  # Convertit les ObjectId en chaînes
    except Exception as e:
        logger.error(f"Error: {e}")
        return None
```

## Modèles Pydantic

Tous les modèles de réponse utilisent alias="_id" afin de convertir automatiquement les ObjectId en chaînes :

```python
class User(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")  # ObjectId → string
    organism_id: str  # Champ sous forme de chaîne pour l'API
    created_at: datetime
```

## Où les identifiants sont-ils utilisés ?

| Collection    | Champs d’identifiant | Type en BDD | Type dans l’API |
| ------------- | -------------------- | ----------- | --------------- |
| users_db      | _id                  | ObjectId    | str             |
| users_db      | organism_id          | ObjectId    | str             |
| users_db      | group_id             | ObjectId    | str             |
| organismes_db | _id                  | ObjectId    | str             |
| preference_db | _id                  | ObjectId    | str             |
| preference_db | organism_id          | ObjectId    | str             |

## Tests

Les tests créent explicitement des ObjectId :

```python
from bson import ObjectId

# Créer un organisme de test
result = mongo_access.organismes_collection.insert_one(org)
test_org_id_obj = result.inserted_id  # ObjectId
test_org_id_str = str(result.inserted_id)  # String pour l'API

# Stocker une préférence avec un ObjectId
pref_doc = {
    "organism_id": test_org_id_obj,  # Stocké sous forme d’ObjectId
    "allowed_models": ["mistral-small"],
}

mongo_access.preference_collection.insert_one(pref_doc)

# Passer l'identifiant sous forme de chaîne dans les headers de l'API
headers = {"X-Organism-ID": test_org_id_str}

response = client.post("/endpoint", headers=headers)
```

## Intégration avec le middleware

Le PreferenceMiddleware reçoit des identifiants sous forme de chaînes depuis les headers, puis la couche CRUD gère automatiquement la conversion :

```python
async def dispatch(self, request: Request, call_next):
    org_id = request.headers.get("X-Organism-ID")  # String provenant du header

    # La couche CRUD convertit automatiquement en ObjectId
    allowed_models = await preferences_crud.obtenir_modeles_autorises_organisme(org_id)

    request.state.allowed_models = allowed_models

    return await call_next(request)
```

## Checklist de migration

Lors de l’ajout de nouvelles entités, suivre ce modèle :

* Stocker les identifiants sous forme d’ObjectId dans MongoDB
* Importer to_object_id et ensure_string_id dans la couche CRUD
* Convertir les chaînes en ObjectId lors des requêtes
* Utiliser alias="_id" dans les modèles Pydantic
* Tester avec la création explicite d’ObjectId
* Documenter les champs d’identifiant dans les commentaires des modèles

## Bénéfices

Cohérence : tous les identifiants suivent le même modèle.

Sécurité des types : la validation des ObjectId empêche les recherches avec des identifiants invalides.

Simplicité : aucune confusion entre chaînes et ObjectId dans la logique métier.

Clarté : séparation nette entre l’API, qui utilise des chaînes, et la base de données, qui utilise des ObjectId.

Performance : l’utilisation du type ObjectId natif de MongoDB est adaptée aux requêtes.

## Modèles courants

### Retourner plusieurs enregistrements

```python
def list_users(self) -> List[dict]:
    users = list(self.db.find())
    return [self._serialiser(u) for u in users]  # Sérialise les ObjectId
```

### Rechercher avec plusieurs identifiants

```python
def get_users_by_ids(self, user_ids: List[str]) -> List[dict]:
    user_id_objs = [to_object_id(uid) for uid in user_ids]

    users = list(self.db.find({"_id": {"$in": user_id_objs}}))

    return [self._serialiser(u) for u in users]
```

### Clés de cache : utiliser des chaînes

```python
cache_key = f"org:{org_id}"  # String, pas ObjectId
```
