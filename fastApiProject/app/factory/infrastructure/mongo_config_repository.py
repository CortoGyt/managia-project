import bson
from typing import Optional, Dict, Any
from fastApiProject.app.factory.domain.ports.model_config_repository import ModelConfigRepository
from fastApiProject.app.crud.model_crud import ModelCRUD

class MongoModelConfigRepository(ModelConfigRepository):
    def __init__(self):
        self.model_crud = ModelCRUD()
        self.collection = self.model_crud.collection

    def _format_config(self, config: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Serialize MongoDB _id to string."""
        if config:
            config["_id"] = str(config["_id"])
        return config

    async def get_by_id(self, model_id: str) -> Optional[Dict[str, Any]]:
        """Fetch config by technical model_id or MongoDB _id."""
        query = {"is_active": True}
        if bson.ObjectId.is_valid(model_id):
            query["$or"] = [{"model_id": model_id}, {"_id": bson.ObjectId(model_id)}]
        else:
            query["model_id"] = model_id

        config = self.collection.find_one(query)
        return self._format_config(config)

    async def get_by_path(self, model_path: str) -> Optional[Dict[str, Any]]:
        """Fetch config by model path (e.g. 'openai/gpt-4o')."""
        config = self.collection.find_one({
            "model_path": model_path,
            "is_active": True
        })
        return self._format_config(config)
