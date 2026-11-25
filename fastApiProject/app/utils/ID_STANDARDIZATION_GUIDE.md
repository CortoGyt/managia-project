# Guide de standardisation des identifiants

## Vue d’ensemble

Ce projet utilise une gestion standardisée des identifiants : les ObjectId sont utilisés en base de données et les chaînes de caractères sont utilisées dans l’API, afin de garantir une gestion cohérente des identifiants dans toute l’application.

* MongoDB : tous les identifiants sont stockés sous forme d’ObjectId (`organism_id`, `user_id`, `group_id`, `_id`)
* Python/FastAPI : le code des endpoints et des services travaille avec des chaînes de caractères
* Conversion chaîne → ObjectId : `vers_object_id`, dans `app/utils/id_utils.py`, appelée au niveau de la couche CRUD
* Conversion ObjectId → chaîne : `_serialiser` dans la couche CRUD, `_serialiser_document` dans les services (classe `ServiceBase`)

## Principes de gestion des identifiants

| Aspect                      | ObjectId en BDD | Chaînes dans l’API | Avantage                                                                 |
| --------------------------- | --------------- | ------------------ | ------------------------------------------------------------------------ |
| Natif de la base de données | Oui             | -                  | Type natif de MongoDB, optimisé pour les requêtes                        |
| Sécurité des types          | Oui             | -                  | Empêche les identifiants invalides et permet des recherches plus rapides |
| Simplicité de l’API         | -               | Oui                | Aucune conversion manuelle dans les endpoints                            |
| Transmission des données    | -               | Oui                | Les chaînes dans les headers et les réponses sont universelles           |
| Séparation claire           | Oui             | Oui                | Séparation nette entre la couche base de données et la couche API        |

## Détails de l’implémentation

### Chaîne vers ObjectId : `vers_object_id` (app/utils/id_utils.py)

`vers_object_id` accepte une chaîne ou un ObjectId et renvoie toujours un ObjectId. Si la valeur n’est pas un identifiant valide, elle lève une `ValueError` : le code appelant doit l’intercepter (ou laisser la couche supérieure le faire) pour ne pas renvoyer une erreur 500.

```python
from app.utils.id_utils import vers_object_id

# Lors d'une requête MongoDB (couche CRUD)
org_id_obj = vers_object_id(org_id_str)  # string → ObjectId

result = db.organismes_db.find_one({"_id": org_id_obj})
```

Certaines classes CRUD ont aussi leur propre méthode d’aide (par exemple `_vers_object_id` dans `organismes_crud.py`, ou `vers_object_ids` pour une liste dans `usage_crud.py`) : pour un nouveau code, préférer la fonction commune.

### ObjectId vers chaîne : deux endroits

* **Couche CRUD** : la méthode `_serialiser` convertit les ObjectId du document avant de le renvoyer.
* **Services** : `ServiceBase._serialiser_document(doc, extra_id_fields)` convertit toujours `_id`, `organism_id`, `primary_admin_id`, `session_id` et les tableaux `admin_ids` et `membres`. Les autres champs d’identifiant (par exemple `group_id`) se passent dans `extra_id_fields`. Le dictionnaire reçu est modifié sur place.

```python
# Dans un service
utilisateur = self._serialiser_document(utilisateur, extra_id_fields=["group_id"])
```

### Modèle CRUD

Les opérations CRUD suivent ce modèle (exemple simplifié) :

```python
def obtenir_preference(self, org_id: str) -> dict | None:
    """Accepte un identifiant sous forme de chaîne provenant de l'API"""
    try:
        org_id_obj = vers_object_id(org_id)  # Conversion en ObjectId pour la BDD
        pref = self.db.find_one({"organism_id": org_id_obj})
        return self._serialiser(pref)  # Convertit les ObjectId en chaînes
    except Exception as e:
        logger.error(f"Erreur : {e}")
        return None
```

## Modèles Pydantic

Les modèles de réponse déclarent l’identifiant avec `alias="_id"`. L’alias fait seulement correspondre la clé `_id` du document au champ `id` du modèle : il **ne convertit pas** l’ObjectId. La conversion en chaîne doit donc avoir été faite avant (par `_serialiser` ou `_serialiser_document`), sinon la validation échoue.

```python
class User(BaseModel):
    id: str | None = Field(default=None, alias="_id")  # clé « _id » du document, déjà convertie en chaîne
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

Le `PreferenceMiddleware` reçoit des identifiants sous forme de chaînes depuis les headers, puis la couche CRUD gère la conversion :

```python
async def dispatch(self, request: Request, call_next):
    org_id = request.headers.get("X-Organism-ID")  # String provenant du header

    # La couche CRUD convertit en ObjectId
    allowed_models = await preferences_crud.obtenir_modeles_autorises_organisme(org_id)

    request.state.allowed_models = allowed_models

    return await call_next(request)
```

## Checklist de migration

Lors de l’ajout de nouvelles entités, suivre ce modèle :

* Stocker les identifiants sous forme d’ObjectId dans MongoDB
* Importer `vers_object_id` (`app.utils.id_utils`) dans la couche CRUD
* Convertir les chaînes en ObjectId lors des requêtes, et gérer la `ValueError` d’un identifiant invalide
* Convertir les ObjectId en chaînes avant de renvoyer un document (`_serialiser`, `_serialiser_document`)
* Utiliser `alias="_id"` dans les modèles Pydantic pour lire la clé `_id` (la conversion en chaîne se fait avant)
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
def lister_utilisateurs(self) -> list[dict]:
    utilisateurs = []
    for utilisateur in self.db.find():
        utilisateurs.append(self._serialiser(utilisateur))  # Sérialise les ObjectId
    return utilisateurs
```

### Rechercher avec plusieurs identifiants

```python
def obtenir_utilisateurs_par_ids(self, user_ids: list[str]) -> list[dict]:
    user_id_objs = []
    for uid in user_ids:
        user_id_objs.append(vers_object_id(uid))

    utilisateurs = []
    for utilisateur in self.db.find({"_id": {"$in": user_id_objs}}):
        utilisateurs.append(self._serialiser(utilisateur))
    return utilisateurs
```

### Clés de cache : utiliser des chaînes

```python
cache_key = f"org:{org_id}"  # String, pas ObjectId
```
