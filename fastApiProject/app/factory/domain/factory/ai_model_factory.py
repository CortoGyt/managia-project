import inspect
from typing import ClassVar

from app.core.logger import get_logger
from app.factory.domain.exceptions import ModelNotFoundError, UnsupportedModelTypeError
from app.factory.domain.models.base import AIModel
from app.factory.domain.models.image import ImageModel
from app.factory.domain.models.text import TextModel
from app.factory.domain.models.video import VideoModel
from app.factory.domain.ports.model_config_repository import ModelConfigRepository

logger = get_logger(__name__)


class AIModelFactory:
    """
    Factory pour instancier dynamiquement les modèles IA (Texte, Image, Vidéo).
    """

    MODEL_MAP: ClassVar[dict[str, type[AIModel]]] = {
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
        Récupère la configuration depuis la base de données et renvoie une instance de modèle prête à l'emploi.
        """
        logger.debug(f"[FACTORY] Démarrage de create pour model_id : {model_id}")

        config = await self.config_repo.get_by_id(model_id)
        logger.debug(f"[FACTORY] Configuration récupérée : {'Succès' if config else 'Aucune'}")

        if not config:
            logger.debug(f"[FACTORY] Tentative de repli sur get_by_path pour : {model_id}")
            config = await self.config_repo.get_by_path(model_id)

        if not config:
            raise ModelNotFoundError(f"Aucune configuration trouvée pour le modèle : {model_id}")

        raw_type = config.get("type", "").lower()
        ModelClass = self.MODEL_MAP.get(raw_type)
        logger.debug(f"[FACTORY] Type de modèle : {raw_type} -> Classe : {ModelClass.__name__ if ModelClass else 'Aucune'}")

        if not ModelClass:
            raise UnsupportedModelTypeError(f"Type de modèle non pris en charge : '{raw_type}'")

        instance = ModelClass(config)

        is_coro = inspect.iscoroutine(instance)
        logger.debug(f"[FACTORY] Type d'instance : {type(instance).__name__}, is_coroutine : {is_coro}")

        return instance
