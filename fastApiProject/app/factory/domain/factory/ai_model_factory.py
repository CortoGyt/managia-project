from typing import Dict, Type
from fastApiProject.app.factory.domain.models.text import TextModel
from fastApiProject.app.factory.domain.models.image import ImageModel
from fastApiProject.app.factory.domain.models.video import VideoModel
from fastApiProject.app.factory.domain.exceptions import ModelNotFoundError, UnsupportedModelTypeError
from fastApiProject.app.factory.domain.ports.model_config_repository import ModelConfigRepository
from fastApiProject.app.factory.domain.models.base import AIModel
from fastApiProject.app.core.logger import get_logger
import inspect

logger = get_logger(__name__)


class AIModelFactory:
    """
    Factory for dynamically instantiating AI models (Text, Image, Video).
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
        Retrieves config from the database and returns a ready-to-use model instance.
        """
        logger.debug(f"[FACTORY] Starting create for model_id: {model_id}")

        config = await self.config_repo.get_by_id(model_id)
        logger.debug(f"[FACTORY] Config retrieved: {'Success' if config else 'None'}")

        if not config:
            logger.debug(f"[FACTORY] Attempting fallback to get_by_path for: {model_id}")
            config = await self.config_repo.get_by_path(model_id)

        if not config:
            raise ModelNotFoundError(f"No configuration found for model: {model_id}")

        raw_type = config.get("type", "").lower()
        ModelClass = self.MODEL_MAP.get(raw_type)
        logger.debug(f"[FACTORY] Model type: {raw_type} -> Class: {ModelClass.__name__ if ModelClass else 'None'}")

        if not ModelClass:
            raise UnsupportedModelTypeError(f"Unsupported model type: '{raw_type}'")

        instance = ModelClass(config)

        is_coro = inspect.iscoroutine(instance)
        logger.debug(f"[FACTORY] Instance type: {type(instance).__name__}, is_coroutine: {is_coro}")

        return instance
