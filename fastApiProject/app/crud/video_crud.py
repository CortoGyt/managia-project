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