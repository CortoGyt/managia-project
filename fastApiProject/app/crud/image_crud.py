import tiktoken
from datetime import datetime, timezone, timedelta
from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from typing import List, Dict, Any

class ImageCRUD:
    def __init__(self, eden_client: EdenAIClient):
        self.db = MongoAccess().image_collection
        self.eden_client = eden_client
        
    @staticmethod
    def is_image_valid(created_at: datetime) -> bool:
        """Vérifie si l'image a été créée il y a moins d'une heure."""
        now = datetime.now(timezone.utc)
        
        # Sécurité si la date arrive sous forme de string
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
            
        # S'assurer que la date est en UTC pour la comparaison
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
            
        return (now - created_at) <= timedelta(hours=1)

    def _count_tokens(self, text: str) -> int:
        try:
            encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        except:
            return len(text.split())

    async def create_image(self, model_instance, prompt: str, user_email: str):
        # 1. Appel Eden AI via le client qui extrait le coût récursivement
        result = await self.eden_client.call_factory_model(model_instance, prompt)
        print(f"[ImageCRUD] Eden AI result: {result}", flush=True)
        
        # Vérifier que la génération a réussi
        image_url = result.get("image_url")
        if not image_url:
            error_msg = f"Failed to generate image: No image_url in response. Response: {result}"
            print(f"[ImageCRUD] ERROR: {error_msg}", flush=True)
            raise Exception(error_msg)
        
        print(f"[ImageCRUD] Image URL extracted: {image_url}", flush=True)
        
        # 2. Préparation du document pour MongoDB
        image_document = {
            "prompt": prompt,
            "image_url": image_url,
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
        
        print(f"[ImageCRUD] Image saved to DB with ID: {res.inserted_id}", flush=True)
        return image_document
    
    async def get_images_by_user(self, email: str) -> List[Dict[str, Any]]:
        try:
            # On trie par date décroissante (plus récent en premier)
            cursor = self.db.find({"user_email": email}).sort("created_at", -1)
            
            valid_images = []
            for img in cursor:
                # On transforme l'ObjectId en string pour le frontend
                img["_id"] = str(img["_id"])
                
                # On n'ajoute l'image que si elle est encore "valide"
                if self.is_image_valid(img.get('created_at')):
                    valid_images.append(img)
                    
            return valid_images
        except Exception as e:
            print(f"Erreur lors de la récupération des images: {e}")
            return []