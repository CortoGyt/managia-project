from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

import bson

from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess


class VideoCRUD:
    def __init__(self, edenai_client: EdenAIClient):
        """
        Initialise une nouvelle instance de la classe avec un client EdenAI.

        Args:
            edenai_client (EdenAIClient): Le client Eden AI pour la génération.
        """
        self.db = MongoAccess().video_collection
        self.db_models = MongoAccess().models_config_collection
        self.edenai_client = edenai_client

    @staticmethod
    def is_video_valid(created_at) -> bool:
        """
        Vérifie si une vidéo est valide en fonction de sa date de création.

        Cette méthode compare la date de création de la vidéo avec l'heure actuelle
        pour déterminer si la vidéo a été créée dans la dernière heure.

        Args:
            created_at (Union[str, datetime]): La date de création de la vidéo. 
                Peut être une chaîne de caractères au format ISO 8601 ou un objet datetime.

        Returns:
            bool: True si la vidéo a été créée dans la dernière heure, False sinon.
        """
        now = datetime.now(timezone.utc)

        # Vérifiez si `created_at` est déjà un objet datetime
        if isinstance(created_at, str):
            # Si c'est une chaîne de caractères, convertir en datetime
            created_at_datetime = datetime.fromisoformat(created_at)
        else:
            # Sinon, considérez qu'il s'agit déjà d'un datetime
            created_at_datetime = created_at

        # S'assurer que le datetime est bien en UTC
        if created_at_datetime.tzinfo is None:
            created_at_datetime = created_at_datetime.replace(tzinfo=timezone.utc)

        return (now - created_at_datetime) <= timedelta(hours=1)
    
    async def create_video(self, prompt: str, user_email: str, created_at: datetime) -> Dict[str, Any]:
        # 1. Config modèle
        model_config = self.db_models.find_one({"name": "Amazon Nova Reel", "is_active": True})
        if not model_config:
            raise Exception("Modèle introuvable ou désactivé.")

        # 2. LANCEMENT (On récupère l'ID payé tout de suite)
        public_id = await self.edenai_client.generate_video_start(
            prompt=prompt,
            provider=model_config["provider"],
            model_id=model_config["model_id"]
        )

        # 3. SAUVEGARDE TEMPORAIRE (Sécurité 0,50€)
        video_data = {
            "prompt": prompt,
            "video_url": "PENDING", # URL temporaire
            "public_id": public_id,   # On garde une trace de ce qu'on a payé
            "user_email": user_email,
            "created_at": created_at,
            "generation_model": {
                "name": model_config["name"],
                "type": model_config["type"],
                "provider": model_config["provider"],
                "model": {
                    "id": model_config["model_id"],
                    "resolution": model_config.get("resolution"),
                    "duration_sec": model_config.get("duration_sec")
                }
            }
        }
        result = self.db.insert_one(video_data)
        video_id = result.inserted_id

        # 4. ATTENTE (Polling)
       # Dans video_crud.py
        try:
            final_url = await self.edenai_client.wait_for_video(public_id, model_config["provider"])
            self.db.update_one({"_id": video_id}, {"$set": {"video_url": final_url}})
            video_data["video_url"] = final_url
            return video_data
        except Exception as e:
            # On log l'erreur mais on ne supprime pas le document !
            print(f"Le polling a échoué mais le job {public_id} est enregistré.")
            raise e
        
    async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        """
        Récupère toutes les vidéos d'un utilisateur et les formate pour l'API.
        """
        # On récupère les vidéos triées par date (plus récentes en premier)
        videos_cursor = self.db.find({"user_email": user_email}).sort("created_at", -1)
        valid_videos = []
        
        for video in videos_cursor:
            # 1. Conversion de l'ObjectId MongoDB en string
            video["_id"] = str(video["_id"])
            
            # 2. Conversion de la date en ISO format (string)
            if isinstance(video.get("created_at"), datetime):
                video["created_at"] = video["created_at"].isoformat()

            # 3. Filtrage : On n'affiche que les vidéos qui ont fini de générer
            # et qui ne sont pas périmées (optionnel selon ton besoin)
            if video.get("video_url") != "PENDING":
                valid_videos.append(video)
                
        return valid_videos

    async def delete_video_by_id(self, video_id: str) -> Dict[str, str]:
        """Supprime une vidéo de la base."""
        try:
            result = self.db.delete_one({"_id": bson.ObjectId(video_id)})
            if result.deleted_count == 1:
                return {"message": "Video deleted successfully"}
            return {"message": "Video not found"}
        except Exception as e:
            raise Exception(f"Failed to delete video: {e}")