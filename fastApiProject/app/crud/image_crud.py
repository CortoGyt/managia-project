import tiktoken
from datetime import datetime, timezone
from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess

class ImageCRUD:
    def __init__(self, eden_client: EdenAIClient):
        self.db = MongoAccess().image_collection
        self.eden_client = eden_client

    def _count_tokens(self, text: str) -> int:
        try:
            encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        except:
            return len(text.split())

    async def create_image(self, model_instance, prompt: str, user_email: str):
        # 1. Appel Eden AI via le client qui extrait le coût récursivement
        result = await self.eden_client.call_factory_model(model_instance, prompt)
        
        # 2. Préparation du document pour MongoDB
        image_document = {
            "prompt": prompt,
            "image_url": result.get("image_url"),
            "user_email": user_email,
            "cost": result.get("cost", 0.0),
            "tokens_in": self._count_tokens(prompt),
            "modelused": model_instance.model_path or model_instance.provider,
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }

        # 3. Insertion en base
        res = self.db.insert_one(image_document)
        image_document["_id"] = res.inserted_id
        
        return image_document
    
    async def get_images_by_user(self, email: str):
        try:
            # On cherche les images par email, triées par date décroissante
            # .find() renvoie un curseur, list() le convertit en liste Python
            cursor = self.db.find({"user_email": email}).sort("created_at", -1)
            return list(cursor)
        except Exception as e:
            print(f"Erreur lors de la récupération des images: {e}")
            return []