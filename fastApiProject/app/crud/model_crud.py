from app.connector.connectorBDD import MongoAccess
from datetime import datetime

class ModelCRUD:
    def __init__(self):
        self.db = MongoAccess().get_db_access()
        self.collection = MongoAccess().models_config_collection

    async def create_model_config(self, config_data: dict):
        config_data["created_at"] = datetime.now().isoformat()
        # Pas de await sur insert_one avec PyMongo
        result = self.collection.insert_one(config_data)
        return str(result.inserted_id)

    async def list_models(self):
        # Récupère tous les modèles actifs
        return list(self.collection.find({"is_active": True}))

    async def get_model_config(self, provider: str, model_type: str = "text"):
        """
        Récupère la configuration précise pour un provider et un type donné.
        Ex: provider="openai", model_type="text" -> retourne le doc avec gpt-4o
        """
        return self.collection.find_one({
            "provider": provider, 
            "type": model_type, 
            "is_active": True
        })