import bson
import tiktoken
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from bson import ObjectId
from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger

logger = get_logger(__name__)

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
        except Exception as e:
            logger.warning(f"tiktoken failed, falling back to word count: {e}")
            return len(text.split())

    async def create_pending_video(self, model_instance, prompt: str, user_email: str) -> Dict[str, Any]:
        """Étape 1 : Lance le job et enregistre le document en 'PENDING'."""
        eden_res = await self.edenai_client.call_factory_model(model_instance, prompt)
        public_id = eden_res.get("public_id")
        
        if not public_id:
            raise RuntimeError("Erreur EdenAI : Aucun public_id reçu.")

        video_data = {
            "prompt": prompt,
            "video_url": "PENDING",
            "public_id": public_id,
            "user_email": user_email,
            "cost": eden_res.get("cost", 0.0),
            "tokens_in": self._count_tokens(prompt),
            "modelused": model_instance.model,
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        
        db_result = self.db.insert_one(video_data)
        video_data["_id"] = db_result.inserted_id
        return video_data

    async def update_video_after_polling(self, db_id: Any, public_id: str, provider: str):
        logger.info(f"!!! Background task started for public_id {public_id} !!!")
    
        try:
            target_id = ObjectId(db_id) if isinstance(db_id, str) else db_id
            
            # On récupère l'URL ET le coût (enfin !)
            final_url, final_cost = await self.edenai_client.wait_for_video(public_id, provider)
            
            if final_url:
                self.db.update_one(
                    {"_id": target_id}, 
                    {"$set": {
                        "video_url": final_url,
                        "cost": final_cost, # On met à jour le vrai coût consommé
                        "status": "COMPLETED"
                    }}
                )
                logger.info(f"DB updated: video ready for {public_id}")
            else:
                # URL is None, so there was an error
                self.db.update_one(
                    {"_id": target_id},
                    {"$set": {
                        "video_url": "FAILED",
                        "cost": final_cost,
                        "status": "FAILED"
                    }}
                )
                logger.warning(f"DB updated: video failed for {public_id}")
        except Exception as e:
            logger.error(f"Critical background task error: {e}")
            # Update with error status
            try:
                target_id = ObjectId(db_id) if isinstance(db_id, str) else db_id
                self.db.update_one(
                    {"_id": target_id},
                    {"$set": {
                        "video_url": "FAILED",
                        "status": "FAILED",
                        "error": str(e)
                    }}
                )
            except Exception as inner_e:
                logger.error(f"Could not update error status in DB: {inner_e}")

    async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        """Récupère les vidéos pour un utilisateur."""
        cursor = self.db.find({"user_email": user_email}).sort("created_at", -1)
        videos = []
        for v in cursor:
            v["_id"] = str(v["_id"])
            videos.append(v)
        return videos

    async def get_all_videos(self, user_email: str = None, sort_by: str = "created_at") -> List[Dict[str, Any]]:
        """
        Récupère les vidéos avec filtrage optionnel par email utilisateur.
        
        Args:
            user_email (str, optional): Email de l'utilisateur pour filtrer les vidéos.
            sort_by (str): Champ pour trier les vidéos (par défaut "created_at").
        
        Returns:
            List[Dict[str, Any]]: Liste des vidéos
        """
        filter_query = {}
        if user_email:
            filter_query["user_email"] = user_email
        
        cursor = self.db.find(filter_query).sort(sort_by, -1)
        videos = []
        for v in cursor:
            v["_id"] = str(v["_id"])
            videos.append(v)
        return videos

    async def delete_video_by_id(self, video_id: str) -> Dict[str, str]:
        """Supprime une vidéo par son ID."""
        try:
            res = self.db.delete_one({"_id": bson.ObjectId(video_id)})
            if res.deleted_count == 1:
                return {"message": "Video deleted successfully"}
            return {"message": "Video not found"}
        except Exception as e:
            raise RuntimeError(f"Failed to delete video: {e}") from e