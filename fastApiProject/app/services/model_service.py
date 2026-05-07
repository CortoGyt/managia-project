from app.crud.model_crud import ModelCRUD
from app.core.logger import get_logger

logger = get_logger(__name__)


class ModelService:
    def __init__(self):
        self.crud = ModelCRUD()

    def _transform(self, model: dict) -> dict:
        """Convert raw MongoDB doc: _id → id, display_name → name."""
        model_copy = model.copy()
        model_copy["id"] = str(model_copy.pop("_id"))
        if "display_name" in model_copy:
            model_copy["name"] = model_copy.pop("display_name")
        return model_copy

    async def create_model(self, config: dict) -> str:
        return await self.crud.create_model_config(config)

    async def get_all_models(self) -> list:
        models = await self.crud.list_models()
        return [self._transform(m) for m in models]

    def get_active_models(self) -> list:
        models = self.crud.list_models()
        return [self._transform(m) for m in models if m.get("is_active", False)]

    def get_active_models_by_type(self, model_type: str) -> list:
        models = self.crud.get_active_models_by_type(model_type)
        return [self._transform(m) for m in models]
