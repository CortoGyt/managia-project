
from app.connector.connectorBDD import MongoAccess
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException
from pymongo.collection import Collection


class BaseCRUD:
    """Classe CRUD de base - toutes les sous-classes héritent de self.mongo_access et self.client
    depuis le singleton MongoAccess.

    REFACTORISÉ : BaseCRUD est le SEUL endroit de la couche CRUD où MongoAccess() est instancié.
    - __init__ appelle MongoAccess() une seule fois (singleton thread-safe)
    - Toutes les sous-classes obtiennent automatiquement self.mongo_access et self.client (connexion)
    - Chaque sous-classe définit son propre self.db (sa collection) dans son __init__
    """

    def __init__(self):
        """Initialise le CRUD avec le singleton MongoAccess. Appelé par toutes les sous-classes via super().__init__()."""
        self.mongo_access = MongoAccess()
        self.client = self.mongo_access.client
        # Les sous-classes définiront self.db = self.mongo_access.collection_name dans leur __init__
        # Cela garantit que toutes les classes CRUD utilisent le même pool de connexions thread-safe

    db: Collection  # Les sous-classes définissent ceci sur leur collection spécifique

    def _serialiser(self, doc: dict | None) -> dict | None:
        """Convertit les champs ObjectId en str sur place. Sûr avec None."""
        if doc is not None:
            for field in ("_id", "organism_id", "group_id", "primary_admin_id"):
                if field in doc and isinstance(doc[field], ObjectId):
                    doc[field] = str(doc[field])
            if "admin_ids" in doc and isinstance(doc["admin_ids"], list):
                admin_ids = []
                for admin_id in doc["admin_ids"]:
                    if isinstance(admin_id, ObjectId):
                        admin_ids.append(str(admin_id))
                    else:
                        admin_ids.append(admin_id)
                doc["admin_ids"] = admin_ids
        return doc

    def _serialiser_liste(self, docs: list) -> list:
        """Sérialise _id pour chaque document d'une liste."""
        for doc in docs:
            self._serialiser(doc)
        return docs

    def _vers_object_id(self, doc_id: str) -> ObjectId:
        """Convertit un identifiant en ObjectId, ou lève une 400 s'il est mal formé."""
        try:
            return ObjectId(doc_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID invalide")

    def _obtenir_par_id(self, doc_id: str) -> dict | None:
        """Renvoie un document par son _id, ou None."""
        return self.db.find_one({"_id": self._vers_object_id(doc_id)})

    def _lister(self, query: dict | None = None, sort_field: str | None = None, sort_dir: int = -1) -> list:
        """Renvoie tous les documents correspondant à la requête (par défaut : tous)."""
        if query is None:
            query = {}
        cursor = self.db.find(query)
        if sort_field:
            cursor = cursor.sort(sort_field, sort_dir)
        return list(cursor)

    def _inserer(self, document: dict) -> dict:
        """Insère un document et lui attache l'_id généré."""
        result = self.db.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    def _mettre_a_jour(self, doc_id: str, fields: dict) -> dict | None:
        """Applique un patch $set à un document. Renvoie le document mis à jour, ou None."""
        if fields:
            self.db.update_one({"_id": self._vers_object_id(doc_id)}, {"$set": fields})
        return self._obtenir_par_id(doc_id)

    def _supprimer(self, doc_id: str) -> bool:
        """Supprime un document par son _id. Renvoie True si supprimé."""
        result = self.db.delete_one({"_id": self._vers_object_id(doc_id)})
        return result.deleted_count > 0
