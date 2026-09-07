import bson
from typing import List, Dict, Any, Optional
from bson.errors import InvalidId
from pymongo.errors import PyMongoError

from app.crud.base_crud import BaseCRUD


class VideoCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.video_collection

    def insert_video(self, video_data: dict):
        return self.db.insert_one(video_data)

    def update_video_status(self, target_id, video_url, cost, status):
        self.db.update_one(
            {"_id": target_id},
            {"$set": {"video_url": video_url, "cost": cost, "status": status}},
        )

    def update_video_error(self, target_id, error):
        self.db.update_one(
            {"_id": target_id},
            {"$set": {"video_url": "FAILED", "status": "FAILED", "error": error}},
        )

    async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
        cursor = self.db.find({"user_email": user_email}).sort("created_at", -1)
        return self._serialize_list(list(cursor))

    async def get_all_videos(self, user_email: str = None, sort_by: str = "created_at", sort_direction: str = "desc") -> List[Dict[str, Any]]:
        query = {"user_email": user_email} if user_email else {}
        # Convert sort_direction string to MongoDB sort value: 1 for asc, -1 for desc
        sort_value = 1 if sort_direction.lower() == "asc" else -1
        cursor = self.db.find(query).sort(sort_by, sort_value)
        return self._serialize_list(list(cursor))

    def get_video_by_id(self, video_id: str) -> Optional[dict]:
        return self._serialize(self._get_by_id(video_id))

    async def delete_video_by_id(self, video_id: str) -> Dict[str, str]:
        try:
            res = self.db.delete_one({"_id": bson.ObjectId(video_id)})
            if res.deleted_count == 1:
                return {"message": "Video deleted successfully"}
            return {"message": "Video not found"}
        except (InvalidId, ValueError, TypeError) as e:
            raise RuntimeError(f"Invalid video id format: {e}") from e
        except PyMongoError as e:
            raise RuntimeError(f"Failed to delete video: {e}") from e
