from app.connector.connectorBDD import MongoAccess

class UsageCRUD:
    def __init__(self):
        self.db = MongoAccess().db # Accès à ta database globale

    async def get_all_user_usage(self, email: str):
        # 1. Récupérer les données des 3 collections
        prompts = list(self.db.prompt_db.find({"user_email": email}))
        images = list(self.db.image_db.find({"user_email": email}))
        videos = list(self.db.video_db.find({"user_email": email}))

        combined = []

        # Mapper les prompts (Texte)
        for p in prompts:
            combined.append({
                "id": str(p["_id"]),
                "type": "text",
                "modelused": p.get("modelused", "unknown"),
                "prompt": p.get("prompt", ""),
                "tokens_in": p.get("tokens_in", 0),
                "tokens_out": p.get("tokens_out", 0),
                "total_tokens": p.get("tokens_in", 0) + p.get("tokens_out", 0),
                "cost": p.get("cost", 0.0),
                "created_at": p.get("created_at")
            })

        # Mapper les images
        for i in images:
            combined.append({
                "id": str(i["_id"]),
                "type": "image",
                "modelused": i.get("modelused", "unknown"),
                "prompt": i.get("prompt", ""),
                "tokens_in": i.get("tokens_in", 0),
                "tokens_out": 0, # Souvent 0 pour l'image
                "total_tokens": i.get("tokens_in", 0),
                "cost": i.get("cost", 0.0),
                "created_at": i.get("created_at")
            })

        # Mapper les vidéos (même logique)
        for v in videos:
            combined.append({
                "id": str(v["_id"]),
                "type": "video",
                "modelused": v.get("modelused", "unknown"),
                "prompt": v.get("prompt", ""),
                "tokens_in": v.get("tokens_in", 0),
                "tokens_out": 0,
                "total_tokens": v.get("tokens_in", 0),
                "cost": v.get("cost", 0.0),
                "created_at": v.get("created_at")
            })

        # Trier par date la plus récente
        combined.sort(key=lambda x: x["created_at"], reverse=True)
        
        total_cost = sum(item["cost"] for item in combined)
        
        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined
        }