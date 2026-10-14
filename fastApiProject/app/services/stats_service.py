from app.core.logger import get_logger
from app.services.base import ServiceBase

logger = get_logger(__name__)

_COLLECTIONS = [
    {"name": "prompt_db", "type": "Text"},
    {"name": "image_db", "type": "Image"},
    {"name": "video_db", "type": "Video"},
]


class StatsService(ServiceBase):
    def __init__(self):
        super().__init__()
        # self.db déjà configuré par ServiceBase.__init__()

    async def get_global_usage(self, user_email: str) -> list:
        summary = []
        for col_info in _COLLECTIONS:
            collection = self.db[col_info["name"]]
            pipeline = [
                {"$match": {"user_email": user_email}},
                {
                    "$group": {
                        "_id": {"$ifNull": ["$modelused", {"$ifNull": ["$generation_model.name", "comparaison"]}]},
                        # Une comparaison porte son coût dans « total_cost » et non dans « cost »
                        "total_cost": {"$sum": {"$ifNull": ["$cost", {"$ifNull": ["$total_cost", 0]}]}},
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
            results = list(collection.aggregate(pipeline))
            summary.extend(results)
        return summary
