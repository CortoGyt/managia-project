from typing import Dict, Type
from app.factory.domain.models.text import TextModel
from app.factory.domain.models.image import ImageModel
from app.factory.domain.models.video import VideoModel
from app.factory.domain.exceptions import ModelNotFoundError, UnsupportedModelTypeError
from app.factory.domain.ports.model_config_repository import ModelConfigRepository
from app.factory.domain.models.base import AIModel
import inspect

class AIModelFactory:
    """
    Factory pour instancier dynamiquement les modèles d'IA (Texte, Image, Vidéo).
    """

    MODEL_MAP: Dict[str, Type[AIModel]] = {
        "text": TextModel,
        "image": ImageModel,
        "video": VideoModel,
        "text_generation": TextModel,
        "image_generation": ImageModel,
        "video_generation": VideoModel
    }

    def __init__(self, config_repo: ModelConfigRepository):
        self.config_repo = config_repo

    async def create(self, model_id: str) -> AIModel:
        """
        Récupère la config en base et retourne l'objet modèle prêt à l'emploi.
        """
        print(f"\n[DEBUG FACTORY] --- Starting create for model_id: {model_id} ---")
        
        # 1. Récupération de la configuration
        config = await self.config_repo.get_by_id(model_id)
        print(f"[DEBUG FACTORY] Config retrieved: {'Success' if config else 'None'}")

        if not config:
            print(f"[DEBUG FACTORY] Attempting fallback to get_by_path for: {model_id}")
            config = await self.config_repo.get_by_path(model_id)
            
        if not config:
            raise ModelNotFoundError(f"Configuration introuvable pour le modèle : {model_id}")

        # 2. Détermination du type et instanciation
        raw_type = config.get("type", "").lower()
        ModelClass = self.MODEL_MAP.get(raw_type)
        print(f"[DEBUG FACTORY] Model type identified: {raw_type} -> Class: {ModelClass.__name__ if ModelClass else 'None'}")

        if not ModelClass:
            raise UnsupportedModelTypeError(f"Le type de modèle '{raw_type}' n'est pas supporté.")

        # 3. Instanciation
        instance = ModelClass(config)
        
        # CRITICAL CHECK: Is the instance we are returning a coroutine?
        is_coro = inspect.iscoroutine(instance)
        print(f"[DEBUG FACTORY] Final Instance type: {type(instance)}")
        print(f"[DEBUG FACTORY] Is Coroutine? {is_coro}")
        print(f"[DEBUG FACTORY] ---------------------------------------------\n")

        return instance