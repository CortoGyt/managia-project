"""
ServiceBase: Fondation pour tous les services MongoDB.
Centralise : initialisation de MongoAccess, analyse des ObjectId, sérialisation des documents.
"""
from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from app.crud.users_crud import UserCRUD
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

logger = get_logger(__name__)


class ServiceBase:
    """Classe de base pour tous les services MongoDB.

    Fournit :
    - self.db, self.client depuis le singleton MongoAccess
    - obtenir_collection(name): accès explicite à la collection (évite les erreurs de typage dans __getattr__)
    - _analyser_id(raw_id, label): analyse ObjectId capturant uniquement InvalidId + TypeError
    - _serialiser_document(doc, extra_id_fields): conversion ObjectId → str pour la réponse API
    """

    def __init__(self):
        """Initialiser avec le singleton MongoAccess."""
        self.mongo = MongoAccess()
        self.db = self.mongo.db
        self.client = self.mongo.client

    def obtenir_collection(self, col_name: str):
        """Obtenir la collection par nom. Accès explicite, évite les erreurs de typage dans __getattr__.

        Args:
            col_name: Nom de la collection (ex., "users_db", "sessions_db")

        Returns:
            pymongo.collection.Collection
        """
        return self.db[col_name]

    def _analyser_id(self, raw_id: str, label: str = "ID") -> ObjectId:
        """Convertir str → ObjectId avec gestion d'erreur appropriée.

        Capture uniquement InvalidId (hex malformé) et TypeError (pas une chaîne).
        Toutes les autres exceptions remontent à l'appelant pour qu'il les gère.

        Args:
            raw_id: Représentation chaîne de ObjectId (hex 24 caractères)
            label: Nom du champ pour les messages d'erreur (ex., "user_id", "group_id")

        Returns:
            bson.ObjectId

        Raises:
            HTTPException: 400 si vide ou malformé, 500 en cas d'erreur de type inattendue
        """
        if not raw_id:
            raise HTTPException(
                status_code=400,
                detail=f"{label} ne peut pas être vide"
            )
        try:
            return ObjectId(raw_id)
        except InvalidId:
            raise HTTPException(
                status_code=400,
                detail=f"Format {label} invalide (doit être une chaîne hex 24 caractères)"
            )
        except TypeError:
            logger.exception(f"Erreur de type lors de l'analyse {label}")
            raise HTTPException(status_code=500, detail="Erreur interne")

    def verifier_acces_ressource(self, resource: dict, current_user, action: str = "access") -> None:
        """
        Lever 403 si l'utilisateur actuel ne peut pas effectuer l'action sur cette ressource.
        SuperAdmin: contourner entièrement.
        Admin: autorisé uniquement si le propriétaire de la ressource est dans la même organisation.
        Tous les autres: propriétaire uniquement (resource["user_email"] == current_user.email).
        """
        if not current_user:
            raise HTTPException(status_code=403, detail=f"Non autorisé à {action} cette ressource")

        owner_email = resource.get("user_email")
        if owner_email == current_user.email:
            return

        roles = current_user.roles or []
        if "SuperAdmin" in roles:
            return

        if "Admin" in roles:
            owner = UserCRUD().obtenir_utilisateur_par_email(owner_email)
            owner_org = owner.get("organism_id") if owner else None
            if owner_org and str(owner_org) == str(current_user.organism_id):
                return
            raise HTTPException(status_code=403, detail=f"Non autorisé à {action} cette ressource")

        raise HTTPException(status_code=403, detail=f"Non autorisé à {action} cette ressource")

    def _serialiser_document(self, doc: dict, extra_id_fields: list | None = None) -> dict:
        """Convertir les ObjectIds en chaînes dans un document. Gère _id + champs ID personnalisés.

        Convertit toujours :
        - _id
        - Clés étrangères standard: organism_id, primary_admin_id, session_id
        - Tous les tableaux contenant des ID: admin_ids, membres

        Peut également convertir les champs ID personnalisés via le paramètre extra_id_fields.

        Args:
            doc: Document MongoDB (dict)
            extra_id_fields: Noms de champs supplémentaires à convertir (ex., ["user_id", "group_id"])

        Returns:
            Document modifié avec ObjectIds sous forme de chaînes. Le dict original est muté.
        """
        if not doc:
            return doc

        # Toujours convertir _id
        if "_id" in doc and isinstance(doc["_id"], ObjectId):
            doc["_id"] = str(doc["_id"])

        # Convertir les champs de clé étrangère standard
        standard_id_fields = ["organism_id", "primary_admin_id", "session_id"]
        for field in standard_id_fields + (extra_id_fields or []):
            if field in doc and isinstance(doc[field], ObjectId):
                doc[field] = str(doc[field])

        # Convertir les tableaux d'ID
        id_array_fields = ["admin_ids", "membres"]
        for field in id_array_fields:
            if field in doc and isinstance(doc[field], list):
                ids_convertis = []
                for item in doc[field]:
                    if isinstance(item, ObjectId):
                        ids_convertis.append(str(item))
                    else:
                        ids_convertis.append(item)
                doc[field] = ids_convertis

        return doc
