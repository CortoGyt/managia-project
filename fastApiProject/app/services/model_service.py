from app.crud.model_crud import ModelCRUD
from app.core.logger import get_logger

logger = get_logger(__name__)

FALLBACK_MODELS = {
    "gpt-4o-mini": {
        "display_name": "GPT-4o Mini",
        "type": "text",
        "provider": "openai",
    },
    "gemini-2.0-flash": {
        "display_name": "Gemini 2.0 Flash",
        "type": "text",
        "provider": "google",
    },
    "mistral-small": {
        "display_name": "Mistral Small",
        "type": "text",
        "provider": "mistral",
    },
    "dall-e-3": {
        "display_name": "DALL-E 3",
        "type": "image",
        "provider": "openai",
    },
    "amazon-nova-reel-1-0": {
        "display_name": "Amazon Nova Reel 1.0",
        "type": "video",
        "provider": "aws",
    },
}


class ModelService:
    def __init__(self):
        self.crud = ModelCRUD()

    def _transform(self, model: dict) -> dict:
        """Convert raw MongoDB doc: _id → id. Provide both display_name and name for compatibility."""
        model_copy = model.copy()

        # Convert MongoDB _id to id
        if "_id" in model_copy:
            model_copy["id"] = str(model_copy.pop("_id"))

        # Fill missing fields from fallback
        fallback = FALLBACK_MODELS.get(model_copy.get("model_id", ""), {})
        if not model_copy.get("display_name") and fallback.get("display_name"):
            model_copy["display_name"] = fallback["display_name"]
        if not model_copy.get("type") and fallback.get("type"):
            model_copy["type"] = fallback["type"]
        if not model_copy.get("provider") and fallback.get("provider"):
            model_copy["provider"] = fallback["provider"]

        # Provide both name and display_name for backwards compatibility
        # display_name = primary name field (from DB)
        # name = alias for display_name (for older components)
        if "display_name" in model_copy and "name" not in model_copy:
            model_copy["name"] = model_copy["display_name"]

        return model_copy

    async def create_model(self, config: dict) -> str:
        return self.crud.create_model_config(config)

    async def get_all_models(self) -> list:
        models = self.crud.list_models()
        return [self._transform(m) for m in models]

    def get_active_models(self) -> list:
        models = self.crud.list_models()
        return [self._transform(m) for m in models if m.get("is_active", False)]

    def get_active_models_by_type(self, model_type: str) -> list:
        models = self.crud.list_models()
        transformed = []

        for model in models:
            transformed_model = self._transform(model)
            if transformed_model.get("type") == model_type:
                transformed.append(transformed_model)

        return transformed
