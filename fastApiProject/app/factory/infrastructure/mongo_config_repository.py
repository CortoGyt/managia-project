from typing import Any

import bson
from app.crud.model_crud import ModelCRUD
from app.factory.domain.ports.model_config_repository import ModelConfigRepository


class MongoModelConfigRepository(ModelConfigRepository):
    def __init__(self):
        self.model_crud = ModelCRUD()
        self.collection = self.model_crud.collection

    def _formater_config(self, config: dict[str, Any] | None) -> dict[str, Any] | None:
        """Serialize MongoDB _id to string."""
        if config:
            config["_id"] = str(config["_id"])
        return config

    async def obtenir_par_id(self, model_id: str) -> dict[str, Any] | None:
        """Fetch config by technical model_id or MongoDB _id."""
        query = {"is_active": True}
        if bson.ObjectId.is_valid(model_id):
            query["$or"] = [{"model_id": model_id}, {"_id": bson.ObjectId(model_id)}]
        else:
            query["model_id"] = model_id

        config = self.collection.find_one(query)
        return self._formater_config(config)

    async def obtenir_par_chemin(self, model_path: str) -> dict[str, Any] | None:
        """Fetch config by model path (e.g. 'openai/gpt-4o')."""
        config = self.collection.find_one({
            "model_path": model_path,
            "is_active": True
        })
        return self._formater_config(config)
