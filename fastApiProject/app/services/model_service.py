from app.core.logger import get_logger
from app.crud.model_crud import ModelCRUD
from app.services.base import ServiceBase

logger = get_logger(__name__)

FALLBACK_MODELS = {
    "gpt-4o-mini": {
        "display_name": "GPT-4o Mini",
        "type": "text",
        "provider": "openai",
    },
    "mistral-small": {
        "display_name": "Mistral Small",
        "type": "text",
        "provider": "mistral",
    },
    "llama3-8b-instruct-v1:0": {
        "display_name": "Llama 3.1 8B Instruct",
        "type": "text",
        "provider": "meta",
    },
    "dall-e-3": {
        "display_name": "DALL-E 3",
        "type": "image",
        "provider": "openai",
    },
    "stable-diffusion-3": {
        "display_name": "Stable Diffusion 3",
        "type": "image",
        "provider": "stabilityai",
    },
    "amazon-nova-reel-1-0": {
        "display_name": "Amazon Nova Reel 1.0",
        "type": "video",
        "provider": "aws",
    },
    "runway-gen-2": {
        "display_name": "Runway Gen-2",
        "type": "video",
        "provider": "runway",
    },
}


class ModelService(ServiceBase):
    def __init__(self):
        super().__init__()
        self.crud = ModelCRUD()

    def _transform(self, model: dict) -> dict:
        """Convertissez le document MongoDB brut : _id → id. Fournissez à la fois display_name et name pour des raisons de compatibilité."""
        model_copy = model.copy()

        # Convertir MongoDB _id en id
        if "_id" in model_copy:
            model_copy["id"] = str(model_copy.pop("_id"))

        # Remplir les champs manquants à partir du modèle de repli
        fallback = FALLBACK_MODELS.get(model_copy.get("model_id", ""), {})
        if not model_copy.get("display_name") and fallback.get("display_name"):
            model_copy["display_name"] = fallback["display_name"]
        if not model_copy.get("type") and fallback.get("type"):
            model_copy["type"] = fallback["type"]
        if not model_copy.get("provider") and fallback.get("provider"):
            model_copy["provider"] = fallback["provider"]

        # Fournir à la fois name et display_name pour des raisons de compatibilité
        # display_name = champ de nom principal (depuis la BD)
        # name = alias pour display_name (pour les composants plus anciens)
        if "display_name" in model_copy and "name" not in model_copy:
            model_copy["name"] = model_copy["display_name"]

        return model_copy

    async def create_model(self, config: dict) -> str:
        return self.crud.create_model_config(config)

    async def get_all_models(self) -> list:
        models = self.crud.list_models()
        result = []
        for m in models:
            result.append(self._transform(m))
        return result

    def get_active_models(self) -> list:
        models = self.crud.list_models()
        result = []
        for m in models:
            if m.get("is_active", False):
                result.append(self._transform(m))
        return result

    def get_active_models_by_type(self, model_type: str) -> list:
        models = self.crud.list_models()
        transformed = []

        for model in models:
            if model.get("is_active", False):
                transformed_model = self._transform(model)
                if transformed_model.get("type") == model_type:
                    transformed.append(transformed_model)

        return transformed
