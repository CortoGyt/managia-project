from app.connector.connectorBDD import MongoAccess
from datetime import datetime

class ModelCRUD:
    def __init__(self):
        self.db = MongoAccess().get_db_access()
        self.collection = self.db["models_config"]

    async def create_model_config(self, config_data: dict):
        config_data["created_at"] = datetime.now().isoformat()
        # Pas de await sur insert_one avec PyMongo
        result = self.collection.insert_one(config_data)
        return str(result.inserted_id)

    async def list_models(self):
        # On transforme le curseur PyMongo en liste standard
        cursor = self.collection.find({})
        return list(cursor)

    async def get_model_config(self, provider: str, model_type: str = "text"):
        # Pas de await sur find_one avec PyMongo
        return self.collection.find_one({
            "provider": provider, 
            "type": model_type, 
            "is_active": True
        })