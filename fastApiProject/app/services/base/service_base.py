"""
ServiceBase: Fondation pour tous les services MongoDB.
Centralise : initialisation de MongoAccess, analyse des ObjectId, sérialisation des documents.
"""
from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

logger = get_logger(__name__)


class ServiceBase:
    """Classe de base pour tous les services MongoDB.

    Fournit :
    - self.db, self.client depuis le singleton MongoAccess
    - get_collection(name): accès explicite à la collection (évite les erreurs de typage dans __getattr__)
    - _parse_id(raw_id, label): analyse ObjectId capturant uniquement InvalidId + TypeError
    - _parse_id_safe(raw_id): retourne None au lieu de lever une exception (opérations par lot)
    - _serialize_doc(doc, extra_id_fields): conversion ObjectId → str pour la réponse API
    - _serialize_docs(docs, extra_id_fields): version par lot
    """

    def __init__(self):
        """Initialiser avec le singleton MongoAccess."""
        self.mongo = MongoAccess()
        self.db = self.mongo.db
        self.client = self.mongo.client

    def get_collection(self, col_name: str):
        """Obtenir la collection par nom. Accès explicite, évite les erreurs de typage dans __getattr__.

        Args:
            col_name: Nom de la collection (ex., "users_db", "sessions_db")

        Returns:
            pymongo.collection.Collection
        """
        return self.db[col_name]

    def _parse_id(self, raw_id: str, label: str = "ID") -> ObjectId:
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

    def _parse_id_safe(self, raw_id: str) -> ObjectId | None:
        """Analyser l'ID mais retourner None au lieu de lever une exception. Pour les opérations par lot.

        Utiliser lors du traitement de tableaux d'ID et un ID incorrect ne devrait pas échouer le lot entier.

        Args:
            raw_id: Représentation chaîne de ObjectId

        Returns:
            bson.ObjectId ou None si l'analyse échoue
        """
        try:
            return ObjectId(raw_id) if raw_id else None
        except (InvalidId, TypeError):
            return None

    def check_resource_access(self, resource: dict, current_user, action: str = "access") -> None:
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
            from app.crud.users_crud import UserCRUD
            owner = UserCRUD().get_user_by_email(owner_email)
            owner_org = owner.get("organism_id") if owner else None
            if owner_org and str(owner_org) == str(current_user.organism_id):
                return
            raise HTTPException(status_code=403, detail=f"Non autorisé à {action} cette ressource")

        raise HTTPException(status_code=403, detail=f"Non autorisé à {action} cette ressource")

    def _serialize_doc(self, doc: dict, extra_id_fields: list | None = None) -> dict:
        """Convertir les ObjectIds en chaînes dans un document. Gère _id + champs ID personnalisés.

        Convertit toujours :
        - _id
        - Clés étrangères standard: organism_id, primary_admin_id, session_id
        - Tous les tableaux contenant des ID: admin_ids, membre_ids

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
        id_array_fields = ["admin_ids", "membre_ids"]
        for field in id_array_fields:
            if field in doc and isinstance(doc[field], list):
                doc[field] = [
                    str(item) if isinstance(item, ObjectId) else item
                    for item in doc[field]
                ]

        return doc

    def _serialize_docs(self, docs: list, extra_id_fields: list | None = None) -> list:
        """Version par lot de _serialize_doc(). Convertir les ObjectIds en chaînes dans la liste des documents.

        Args:
            docs: Liste de documents MongoDB (dicts)
            extra_id_fields: Noms de champs supplémentaires à convertir

        Returns:
            Liste de documents modifiés avec ObjectIds sous forme de chaînes
        """
        return [self._serialize_doc(doc, extra_id_fields) for doc in docs]
