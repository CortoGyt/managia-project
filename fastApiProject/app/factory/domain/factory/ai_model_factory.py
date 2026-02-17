from typing import Dict, Type
from app.factory.domain.models.text import TextModel
from app.factory.domain.models.image import ImageModel
from app.factory.domain.models.video import VideoModel
from app.factory.domain.exceptions import ModelNotFoundError, UnsupportedModelTypeError
from app.factory.domain.ports.model_config_repository import ModelConfigRepository
from app.factory.domain.models.base import AIModel

class AIModelFactory:
    """
    Factory pour instancier dynamiquement les modèles d'IA (Texte, Image, Vidéo).
    """

    # Mapping des types de modèles vers leurs classes respectives
    MODEL_MAP: Dict[str, Type[AIModel]] = {
        "text": TextModel,
        "image": ImageModel,
        "video": VideoModel,
        # Alias pour la flexibilité des données en base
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
        # 1. Récupération de la configuration
        print(f"DEBUG: Factory reçois model_id = {model_id}")
        config = await self.config_repo.get_by_id(model_id)

        if not config:
            # Optionnel : Tentative de récupération par path si l'ID échoue
            config = await self.config_repo.get_by_path(model_id)
            
        if not config:
            raise ModelNotFoundError(f"Configuration introuvable pour le modèle : {model_id}")

        # 2. Détermination du type et instanciation
        raw_type = config.get("type", "").lower()
        ModelClass = self.MODEL_MAP.get(raw_type)

        if not ModelClass:
            raise UnsupportedModelTypeError(f"Le type de modèle '{raw_type}' n'est pas supporté.")

        return ModelClass(config)