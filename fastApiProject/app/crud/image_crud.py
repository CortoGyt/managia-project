from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.logger import get_logger
from app.crud.base_crud import BaseCRUD
from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class ImageCRUD(BaseCRUD):

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.image_collection

    @staticmethod
    def est_image_valide(created_at: datetime) -> bool:
        now = datetime.now(timezone.utc)
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return (now - created_at) <= timedelta(hours=1)

    def inserer_document_image(self, image_document: dict):
        res = self.db.insert_one(image_document)
        image_document["_id"] = res.inserted_id
        return image_document

    async def obtenir_images_par_utilisateur(self, email: str) -> list[dict[str, Any]]:
        try:
            cursor = self.db.find({"user_email": email}).sort("created_at", -1)
            return self._serialiser_liste(list(cursor))
        except PyMongoError as e:
            logger.error(f"Erreur lors de la récupération des images de l'utilisateur : {type(e).__name__}: {e}")
            return []

    def obtenir_image_par_id(self, image_id: str) -> dict | None:
        return self._serialiser(self._obtenir_par_id(image_id))

    async def supprimer_image_par_id(self, image_id: str) -> dict:
        try:
            result = self.db.delete_one({"_id": ObjectId(image_id)})
            if result.deleted_count == 1:
                return {"message": "Image supprimée", "deleted_count": 1}
            return {"message": "Image non trouvée", "deleted_count": 0}
        except (InvalidId, ValueError, TypeError) as e:
            logger.error(f"Format d'ID d'image invalide : {type(e).__name__}: {e}")
            return {"message": "Format d'ID d'image invalide", "deleted_count": 0}
        except PyMongoError as e:
            logger.error(f"Erreur lors de la suppression de l'image : {type(e).__name__}: {e}")
            return {"message": str(e), "deleted_count": 0}
