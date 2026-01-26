from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
import bson
from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from app.core.config import settings

        
class ImageCRUD:
    def __init__(self, eden_client: EdenAIClient):
        self.db = MongoAccess().image_collection
        self.eden_client = eden_client

    @staticmethod
    def is_image_valid(created_at) -> bool:
        now = datetime.now(timezone.utc)

        if isinstance(created_at, str):
            created_at_datetime = datetime.fromisoformat(created_at)
        else:
            created_at_datetime = created_at

        if created_at_datetime.tzinfo is None:
            created_at_datetime = created_at_datetime.replace(tzinfo=timezone.utc)

        return (now - created_at_datetime) <= timedelta(hours=1)

    async def create_image(
        self, 
        prompt: str, 
        user_email: str, 
        created_at: datetime, 
        model_path: str = None  # optionnel
    ) -> Dict[str, Any]:
        """
        Crée une image via EdenAI et l'enregistre dans la base de données.
        """
        # utiliser le modèle par défaut si aucun fourni
        model_path = model_path or settings.EDEN_IMAGE_MODEL_DEFAULT
        resolution = settings.EDEN_IMAGE_RESOLUTION_DEFAULT

        # Génération via EdenAI
        result = await self.eden_client.generate_image(
            prompt=prompt,
            model_path=model_path,
            resolution=resolution
        )
        image_url = result["image_urls"][0]  # Première image générée
        cost = result["cost"]

        image_data = {
            "prompt": prompt,
            "image_url": image_url,
            "user_email": user_email,
            "cost": cost,
            "created_at": created_at
        }

        # Insertion dans MongoDB
        db_result = self.db.insert_one(image_data)
        image_id = db_result.inserted_id

        return {
            "image_id": str(image_id),
            "message": "Image created successfully",
            **image_data
        }

    async def get_image(self, image_id: str) -> Dict[str, Any]:
        return await self.db.find_one({"_id": bson.ObjectId(image_id)})

    async def get_images_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        images_cursor = self.db.find({"user_email": user_email})
        valid_images = []
        for image in images_cursor:
            if 'created_at' in image and self.is_image_valid(image['created_at']):
                valid_images.append(image)
        return valid_images

    async def delete_image_by_id(self, image_id: str):
        try:
            delete_result = self.db.delete_one({"_id": bson.ObjectId(image_id)})
            if delete_result.deleted_count == 1:
                return {"message": "Image deleted successfully"}
            else:
                return {"message": "Image not found"}
        except Exception as e:
            raise Exception(f"Failed to delete image: {e}")
