import bson
import httpx
import tiktoken
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from app.core.config import settings

class ImageCRUD:
    def __init__(self, eden_client: EdenAIClient):
        self.db = MongoAccess().image_collection
        self.eden_client = eden_client
        self.imgbb_api_key = settings.IMGBB_API_KEY 

    @staticmethod
    def is_image_valid(created_at: datetime) -> bool:
        """Vérifie si l'image a été créée il y a moins d'une heure."""
        now = datetime.now(timezone.utc)
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return (now - created_at) <= timedelta(hours=1)

    def _count_tokens(self, text: str) -> int:
        """Calcul précis des tokens du prompt."""
        try:
            encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        except:
            return len(text.split())

    async def _upload_to_imgbb(self, base64_image: str) -> str:
        """Héberge l'image sur ImgBB avec gestion d'erreur détaillée."""
        # Si c'est déjà une URL (Eden AI renvoie parfois l'un ou l'autre), on ne fait rien
        if base64_image.startswith("http"):
            print(f"L'image est déjà une URL, on ignore l'upload ImgBB.")
            return base64_image

        # Nettoyage du préfixe Base64 si présent
        if "base64," in base64_image:
            base64_image = base64_image.split("base64,")[1]

        async with httpx.AsyncClient() as client:
            try:
                # Utilisation de 'files' pour forcer le multipart/form-data (plus robuste pour les gros Base64)
                payload = {
                    "key": (None, self.imgbb_api_key),
                    "image": (None, base64_image)
                }
                
                response = await client.post(
                    "https://api.imgbb.com/1/upload",
                    files=payload, # Changement ici : 'files' au lieu de 'data'
                    timeout=60.0   # Augmentation du timeout à 60s
                )

                if response.status_code == 200:
                    return response.json()["data"]["url"]
                else:
                    print(f"ERREUR IMGBB ({response.status_code}): {response.text}")
                    return "https://via.placeholder.com/512?text=ImgBB+Error+Status"

            except Exception as e:
                print(f"EXCEPTION LORS DE L'UPLOAD IMGBB : {str(e)}")
                return "https://via.placeholder.com/512?text=Upload+Exception"

    async def create_image(
        self, 
        model_instance, 
        prompt: str, 
        user_email: str, 
        created_at: datetime
    ) -> Dict[str, Any]:
        """Gère le cycle complet : EdenAI -> ImgBB -> MongoDB."""
        
        # 1. Appel EdenAI via la méthode universelle de la Factory
        result = await self.eden_client.call_factory_model(model_instance, prompt)
        
        # 2. Upload vers ImgBB
        secure_url = await self._upload_to_imgbb(result["image_url"])

        # 3. Préparation du document pour MongoDB (Dashboard Ready)
        image_data = {
            "prompt": prompt,
            "image_url": secure_url, 
            "user_email": user_email,
            "cost": result["cost"],
            "tokens_in": self._count_tokens(prompt),      
            "modelused": model_instance.model_path,
            "created_at": created_at,
            "type": "image"
        }

        # 4. Insertion
        db_result = self.db.insert_one(image_data)
        image_data["_id"] = str(db_result.inserted_id)
        
        return image_data
        
    def get_images_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        """Récupère les images valides d'un utilisateur."""
        cursor = self.db.find({"user_email": user_email})
        valid_images = []
        for img in cursor:
            img["_id"] = str(img["_id"])
            if self.is_image_valid(img.get('created_at')):
                valid_images.append(img)
        return valid_images

    async def delete_image_by_id(self, image_id: str) -> Dict[str, str]:
        """Supprime une image par son ID."""
        try:
            res = self.db.delete_one({"_id": bson.ObjectId(image_id)})
            return {"message": "Image deleted successfully"} if res.deleted_count > 0 else {"message": "Image not found"}
        except Exception as e:
            raise Exception(f"Failed to delete image: {e}")