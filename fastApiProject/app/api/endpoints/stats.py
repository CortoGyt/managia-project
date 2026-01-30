from fastapi import APIRouter, Security
from app.api.dependencies import get_current_user
from app.connector.connectorBDD import MongoAccess

router = APIRouter()
db = MongoAccess()

@router.get("/global-usage")
async def get_global_usage(current_user=Security(get_current_user)):
    user_email = current_user.email
    
    # On définit les collections à scanner
    collections = [
        {"name": "text_collection", "type": "Texte"},
        {"name": "image_collection", "type": "Image"},
        {"name": "video_collection", "type": "Vidéo"}
    ]
    
    summary = []

    for col_info in collections:
        collection = getattr(db, col_info["name"])
        
        pipeline = [
            {"$match": {"user_email": user_email}},
            {
                "$group": {
                    "_id": {
                        # On s'adapte aux différents schémas de nommage des modèles
                        "$ifNull": ["$modelused", "$generation_model.name"]
                    },
                    "total_cost": {"$sum": "$cost"},
                    "total_tokens_in": {"$sum": "$tokens_in"},
                    "total_tokens_out": {"$sum": {"$ifNull": ["$tokens_out", 0]}},
                    "request_count": {"$sum": 1}
                }
            },
            {
                "$project": {
                    "model": "$_id",
                    "type": {"$literal": col_info["type"]},
                    "total_cost": {"$round": ["$total_cost", 4]},
                    "total_tokens": {"$add": ["$total_tokens_in", "$total_tokens_out"]},
                    "request_count": 1,
                    "_id": 0
                }
            }
        ]
        
        results = await collection.aggregate(pipeline).to_list(length=100)
        summary.extend(results)

    return summary