from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger

logger = get_logger(__name__)

_COLLECTIONS = [
    {"name": "text_collection", "type": "Texte"},
    {"name": "image_collection", "type": "Image"},
    {"name": "video_collection", "type": "Vidéo"},
]


class StatsService:
    def __init__(self):
        self.db = MongoAccess()

    async def get_global_usage(self, user_email: str) -> list:
        summary = []
        for col_info in _COLLECTIONS:
            collection = getattr(self.db, col_info["name"])
            pipeline = [
                {"$match": {"user_email": user_email}},
                {
                    "$group": {
                        "_id": {"$ifNull": ["$modelused", "$generation_model.name"]},
                        "total_cost": {"$sum": "$cost"},
                        "total_tokens_in": {"$sum": "$tokens_in"},
                        "total_tokens_out": {"$sum": {"$ifNull": ["$tokens_out", 0]}},
                        "request_count": {"$sum": 1},
                    }
                },
                {
                    "$project": {
                        "model": "$_id",
                        "type": {"$literal": col_info["type"]},
                        "total_cost": {"$round": ["$total_cost", 4]},
                        "total_tokens": {"$add": ["$total_tokens_in", "$total_tokens_out"]},
                        "request_count": 1,
                        "_id": 0,
                    }
                },
            ]
            results = await collection.aggregate(pipeline).to_list(length=100)
            summary.extend(results)
        return summary
