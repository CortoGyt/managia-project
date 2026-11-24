from typing import Any

import bson
from app.crud.base_crud import BaseCRUD
from bson.errors import InvalidId
from pymongo.errors import PyMongoError


class VideoCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.video_collection

    def inserer_video(self, video_data: dict):
        return self.db.insert_one(video_data)

    def mettre_a_jour_statut_video(self, target_id, video_url, cost, status):
        self.db.update_one(
            {"_id": target_id},
            {"$set": {"video_url": video_url, "cost": cost, "status": status}},
        )

    def mettre_a_jour_erreur_video(self, target_id, error):
        self.db.update_one(
            {"_id": target_id},
            {"$set": {"video_url": "FAILED", "status": "FAILED", "error": error}},
        )

    async def obtenir_videos_par_utilisateur(self, user_email: str) -> list[dict[str, Any]]:
        cursor = self.db.find({"user_email": user_email}).sort("created_at", -1)
        return self._serialiser_liste(list(cursor))

    async def obtenir_toutes_les_videos(self, user_email: str | None = None, sort_by: str = "created_at", sort_direction: str = "desc") -> list[dict[str, Any]]:
        query = {"user_email": user_email} if user_email else {}
        # Convertit la chaîne sort_direction en valeur de tri MongoDB : 1 pour asc, -1 pour desc
        sort_value = 1 if sort_direction.lower() == "asc" else -1
        cursor = self.db.find(query).sort(sort_by, sort_value)
        return self._serialiser_liste(list(cursor))

    async def obtenir_toutes_les_videos_pour_emails(self, user_emails: list[str], sort_by: str = "created_at", sort_direction: str = "desc") -> list[dict[str, Any]]:
        """
        Récupère toutes les vidéos de plusieurs utilisateurs (typiquement tout un organisme).

        Args:
            user_emails: Liste d'adresses email d'utilisateurs
            sort_by: Champ de tri (par défaut : created_at)
            sort_direction: Sens du tri - 'asc' ou 'desc' (par défaut : 'desc')

        Returns:
            Liste des documents vidéo correspondant à l'un des emails fournis
        """
        if not user_emails:
            return []

        query = {"user_email": {"$in": user_emails}}
        sort_value = 1 if sort_direction.lower() == "asc" else -1
        cursor = self.db.find(query).sort(sort_by, sort_value)
        return self._serialiser_liste(list(cursor))

    def obtenir_video_par_id(self, video_id: str) -> dict | None:
        return self._serialiser(self._obtenir_par_id(video_id))

    async def supprimer_video_par_id(self, video_id: str) -> dict[str, str]:
        try:
            res = self.db.delete_one({"_id": bson.ObjectId(video_id)})
            if res.deleted_count == 1:
                return {"message": "Vidéo supprimée avec succès"}
            return {"message": "Vidéo introuvable"}
        except (InvalidId, ValueError, TypeError) as e:
            raise RuntimeError(f"Format d'ID de vidéo invalide : {e}") from e
        except PyMongoError as e:
            raise RuntimeError(f"Échec de la suppression de la vidéo : {e}") from e
