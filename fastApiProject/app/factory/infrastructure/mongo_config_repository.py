from app.factory.domain.ports.model_config_repository import ModelConfigRepository
from app.connector.connectorBDD import MongoAccess

class MongoModelConfigRepository(ModelConfigRepository):
    def __init__(self):
        self.collection = MongoAccess().models_config_collection

    async def get_by_id(self, model_id: str) -> dict:
        # Get document in mongo
        config = self.collection.find_one({"model_id": model_id, "is_active": True})
        if config:
            config["_id"] = str(config["_id"]) # clean l'ID
        return config