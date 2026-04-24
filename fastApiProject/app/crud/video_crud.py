import bson
from app.connector.connectorBDD import MongoAccess
from typing import List, Dict, Any

class VideoCRUD:
    def __init__(self):
        self.db = MongoAccess().video_collection

    def insert_video(self, video_data: dict):
        return self.db.insert_one(video_data)

    def update_video_status(self, target_id, video_url, cost, status):
        self.db.update_one(
            {"_id": target_id},
            {"$set": {
                "video_url": video_url,
                "cost": cost,
                "status": status
            }}
        )

    def update_video_error(self, target_id, error):
        self.db.update_one(
            {"_id": target_id},
            {"$set": {
                "video_url": "FAILED",
                "status": "FAILED",
                "error": error
            }}
        )

    async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        cursor = self.db.find({"user_email": user_email}).sort("created_at", -1)
        videos = []
        for v in cursor:
            v["_id"] = str(v["_id"])
            videos.append(v)
        return videos

    async def get_all_videos(self, user_email: str = None, sort_by: str = "created_at") -> List[Dict[str, Any]]:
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
        try:
            res = self.db.delete_one({"_id": bson.ObjectId(video_id)})
            if res.deleted_count == 1:
                return {"message": "Video deleted successfully"}
            return {"message": "Video not found"}
        except Exception as e:
            raise RuntimeError(f"Failed to delete video: {e}") from e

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