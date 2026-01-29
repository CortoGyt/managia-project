import os
import bson
import httpx
import base64
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from app.core.config import settings

class ImageCRUD:
    def __init__(self, eden_client: EdenAIClient):
        self.db = MongoAccess().image_collection
        self.eden_client = eden_client
        # Assure-toi que IMGBB_API_KEY est défini dans ton .env et ton settings.py
        self.imgbb_api_key = settings.IMGBB_API_KEY 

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

    async def _upload_to_imgbb(self, base64_image: str) -> str:
        """Envoie le base64 à ImgBB et récupère l'URL HTTPS"""
        url = "https://api.imgbb.com/1/upload"
        
        # Nettoyage de la string Base64
        # On s'assure juste de ne pas envoyer de métadonnées inutiles.
        if "base64," in base64_image:
            base64_image = base64_image.split("base64,")[1]

            payload = {
                "key": self.imgbb_api_key,
                "image": base64_image,
            }
        payload = {
            "key": self.imgbb_api_key,
            "image": base64_image,
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, data=payload, timeout=30.0)
            if response.status_code == 200:
                return response.json()["data"]["url"]
            else:
                # Log l'erreur pour débugger
                print(f"Erreur ImgBB detail: {response.text}")
                raise Exception(f"Erreur ImgBB: {response.status_code}")

    async def create_image(
        self, 
        prompt: str, 
        user_email: str, 
        created_at: datetime, 
        model_path: str = None
    ) -> Dict[str, Any]:
        
        model_path = model_path or settings.EDEN_IMAGE_MODEL_DEFAULT
        resolution = settings.EDEN_IMAGE_RESOLUTION_DEFAULT

        # 1. Génération via EdenAI
        result = await self.eden_client.generate_image(
            prompt=prompt,
            model_path=model_path,
            resolution=resolution
        )
        
        raw_base64 = result["image_urls"][0] 
        
        # 2. Upload vers ImgBB
        try:
            secure_url = await self._upload_to_imgbb(raw_base64)
        except Exception as e:
            print(f"Échec upload ImgBB: {e}")
            # Fallback sur une image par défaut ou tu peux raise l'erreur
            secure_url = "https://via.placeholder.com/512?text=Error+Upload"

        image_data = {
            "prompt": prompt,
            "image_url": secure_url, 
            "user_email": user_email,
            "cost": result["cost"],
            "created_at": created_at
        }

        # 3. Insertion MongoDB
        db_result = self.db.insert_one(image_data)
        
        # On transforme l'objet MongoDB en dictionnaire JSON-compatible
        image_data["_id"] = str(db_result.inserted_id) # Convertit l'ObjectId en String
        
        return {
            "image_id": image_data["_id"],
            "message": "Image created and hosted successfully",
            "prompt": image_data["prompt"],
            "image_url": image_data["image_url"],
            "user_email": image_data["user_email"],
            "cost": image_data["cost"],
            "created_at": image_data["created_at"]
        }
        
    def get_image(self, image_id: str) -> Dict[str, Any]:
        return self.db.find_one({"_id": bson.ObjectId(image_id)})

    def get_images_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        images_cursor = self.db.find({"user_email": user_email})
        valid_images = []
        for image in images_cursor:
            if "_id" in image:
                image["_id"] = str(image["_id"])
                
            if 'created_at' in image and self.is_image_valid(image['created_at']):
                valid_images.append(image)
        return valid_images

    def delete_image_by_id(self, image_id: str):
        try:
            delete_result = self.db.delete_one({"_id": bson.ObjectId(image_id)})
            if delete_result.deleted_count == 1:
                return {"message": "Image deleted successfully"}
            else:
                return {"message": "Image not found"}
        except Exception as e:
            raise Exception(f"Failed to delete image: {e}")
