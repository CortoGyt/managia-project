from app.connector.connectorBDD import MongoAccess
from datetime import datetime

class ModelCRUD:
    def __init__(self):
        self.db = MongoAccess().get_db_access()
        self.collection = MongoAccess().models_config_collection

    def create_model_config(self, config_data: dict):
        config_data["created_at"] = datetime.now().isoformat()
        result = self.collection.insert_one(config_data)
        return str(result.inserted_id)

    def list_models(self):
        # Récupère tous les modèles actifs
        return list(self.collection.find({"is_active": True}))

    def get_model_config(self, provider: str, model_type: str = "text"):
            return self.collection.find_one({
                "provider": provider, 
                "type": model_type, 
                "is_active": True
            })
    
    def get_active_models_by_type(self, model_type: str):
        """Récupère les modèles actifs pour un type spécifique (ex: 'text')"""
        return list(self.collection.find({
            "type": model_type, 
            "is_active": True
        }))