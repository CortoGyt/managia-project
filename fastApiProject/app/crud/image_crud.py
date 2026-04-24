import tiktoken
from datetime import datetime, timezone, timedelta
from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from typing import List, Dict, Any

logger = get_logger(__name__)

class ImageCRUD:

    def __init__(self):
        self.db = MongoAccess().image_collection
        
    @staticmethod
    def is_image_valid(created_at: datetime) -> bool:
        """Vérifie si l'image a été créée il y a moins d'une heure."""
        now = datetime.now(timezone.utc)
        
        # Sécurité si la date arrive sous forme de string
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
            
        # S'assurer que la date est en UTC pour la comparaison
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
            
        return (now - created_at) <= timedelta(hours=1)




    def insert_image_document(self, image_document: dict):
        res = self.db.insert_one(image_document)
        image_document["_id"] = res.inserted_id
        return image_document
    
    async def get_images_by_user(self, email: str) -> List[Dict[str, Any]]:
        try:
            # On trie par date décroissante (plus récent en premier)
            cursor = self.db.find({"user_email": email}).sort("created_at", -1)
            
            images = []
            for img in cursor:
                # On transforme l'ObjectId en string pour le frontend
                img["_id"] = str(img["_id"])
                images.append(img)
                    
            return images
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des images: {e}")
            return []

    async def delete_image_by_id(self, image_id: str) -> dict:
        """Delete image by Mongo _id. Return result dict."""
        from bson import ObjectId
        try:
            result = self.db.delete_one({"_id": ObjectId(image_id)})
            if result.deleted_count == 1:
                return {"message": "Image deleted", "deleted_count": 1}
            else:
                return {"message": "Image not found", "deleted_count": 0}
        except Exception as e:
            logger.error(f"Error deleting image: {e}")
            return {"message": str(e), "deleted_count": 0}