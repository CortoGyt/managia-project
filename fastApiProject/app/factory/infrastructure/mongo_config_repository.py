import bson
from typing import Optional, Dict, Any
from app.factory.domain.ports.model_config_repository import ModelConfigRepository
from app.connector.connectorBDD import MongoAccess

class MongoModelConfigRepository(ModelConfigRepository):
    def __init__(self):
        """Initialise l'accès à la collection des configurations de modèles."""
        self.collection = MongoAccess().models_config_collection

    def _format_config(self, config: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Nettoie le document MongoDB pour l'usage applicatif."""
        if config:
            config["_id"] = str(config["_id"])
        return config

    async def get_by_id(self, model_id: str) -> Optional[Dict[str, Any]]:
        """
        Récupère une config par son ID technique (model_id) ou son _id MongoDB.
        """
        query = {"is_active": True}
        
        # On tente de matcher soit le champ personnalisé 'model_id', soit l'identifiant technique '_id'
        if bson.ObjectId.is_valid(model_id):
            query["$or"] = [{"model_id": model_id}, {"_id": bson.ObjectId(model_id)}]
        else:
            query["model_id"] = model_id

        config = self.collection.find_one(query)
        return self._format_config(config)

    async def get_by_path(self, model_path: str) -> Optional[Dict[str, Any]]:
        """
        Récupère une config par son chemin technique (ex: 'openai/gpt-4o').
        Utile quand le frontend envoie directement le nom du modèle.
        """
        config = self.collection.find_one({
            "model_path": model_path, 
            "is_active": True
        })
        return self._format_config(config)