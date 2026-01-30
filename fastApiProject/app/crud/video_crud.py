import bson
import tiktoken
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess

class VideoCRUD:
    def __init__(self, edenai_client: EdenAIClient):
        self.db = MongoAccess().video_collection
        self.edenai_client = edenai_client

    @staticmethod
    def is_video_valid(created_at: datetime) -> bool:
        """Vérifie si la vidéo a été créée il y a moins d'une heure."""
        now = datetime.now(timezone.utc)
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return (now - created_at) <= timedelta(hours=1)

    def _count_tokens(self, text: str) -> int:
        """Calcul des tokens du prompt."""
        try:
            encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        except:
            return len(text.split())

    async def create_video(self, model_instance, prompt: str, user_email: str, created_at: datetime) -> Dict[str, Any]:
        """Gère le cycle complet : Lancement EdenAI -> MongoDB (Pending) -> Polling -> MongoDB (Final)."""
        
        # 1. Lancement du job via la Factory
        eden_res = await self.edenai_client.call_factory_model(model_instance, prompt)
        public_id = eden_res.get("public_id")
        
        if not public_id:
            raise Exception("Erreur EdenAI : Job ID non reçu.")

        # 2. Préparation du document initial (Statut en attente)
        video_data = {
            "prompt": prompt,
            "video_url": "PENDING",
            "public_id": public_id,
            "user_email": user_email,
            "cost": eden_res.get("cost", 0.0),
            "tokens_in": self._count_tokens(prompt),
            "modelused": model_instance.model_path,
            "type": "video",
            "created_at": created_at
        }
        
        db_result = self.db.insert_one(video_data)
        video_id = db_result.inserted_id

        # 3. Polling (Attente du résultat)
        try:
            final_url = await self.edenai_client.wait_for_video(public_id, model_instance.provider)
            
            if not final_url:
                final_url = "ERROR_URL_NOT_FOUND" # Évite le crash Pydantic

            # 4. Mise à jour finale en base
            self.db.update_one({"_id": video_id}, {"$set": {"video_url": final_url}})
            
            # MISE À JOUR DE L'OBJET DE RETOUR
            video_data["video_url"] = final_url
            video_data["_id"] = str(video_id)
            
            return video_data
            
        except Exception as e:
            print(f"POLLING FAILED: {e}")
            self.db.update_one({"_id": video_id}, {"$set": {"video_url": "FAILED"}})
            video_data["video_url"] = "FAILED"
            video_data["_id"] = str(video_id)
            return video_data

    async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        """Récupère les vidéos valides pour un utilisateur."""
        cursor = self.db.find({"user_email": user_email})
        valid_videos = []
        for v in cursor:
            v["_id"] = str(v["_id"])
            if self.is_video_valid(v.get('created_at')):
                valid_videos.append(v)
        return valid_videos

    async def delete_video_by_id(self, video_id: str) -> Dict[str, str]:
        """Supprime une vidéo par son ID."""
        try:
            res = self.db.delete_one({"_id": bson.ObjectId(video_id)})
            if res.deleted_count == 1:
                return {"message": "Video deleted successfully"}
            return {"message": "Video not found"}
        except Exception as e:
            raise Exception(f"Failed to delete video: {e}")