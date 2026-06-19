from datetime import datetime, timezone, timedelta
from bson import ObjectId
from typing import List, Dict, Any

from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.crud.base_crud import BaseCRUD

logger = get_logger(__name__)


class ImageCRUD(BaseCRUD):

    def __init__(self):
        self.db = MongoAccess().image_collection

    @staticmethod
    def is_image_valid(created_at: datetime) -> bool:
        now = datetime.now(timezone.utc)
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return (now - created_at) <= timedelta(hours=1)

    def insert_image_document(self, image_document: dict):
        res = self.db.insert_one(image_document)
        image_document["_id"] = res.inserted_id
        return image_document

    async def get_images_by_user(self, email: str) -> List[Dict[str, Any]]:
        try:
            cursor = self.db.find({"user_email": email}).sort("created_at", -1)
            return self._serialize_list(list(cursor))
        except Exception as e:
            logger.error(f"Error fetching images for user: {e}")
            return []

    async def delete_image_by_id(self, image_id: str) -> dict:
        try:
            result = self.db.delete_one({"_id": ObjectId(image_id)})
            if result.deleted_count == 1:
                return {"message": "Image deleted", "deleted_count": 1}
            return {"message": "Image not found", "deleted_count": 0}
        except Exception as e:
            logger.error(f"Error deleting image: {e}")
            return {"message": str(e), "deleted_count": 0}
