from app.factory.domain.models.text import TextModel
from app.factory.domain.models.image import ImageModel
from app.factory.domain.models.video import VideoModel
from app.factory.domain.exceptions import ModelNotFoundError, UnsupportedModelTypeError
from app.factory.domain.ports.model_config_repository import ModelConfigRepository

class AIModelFactory:
    """
    Factory pour créer des instances de modèles d'IA à partir d'une configuration.

    La factory récupère la configuration depuis un repository et instancie
    le modèle correspondant au type (texte, image, vidéo).
    """

    MODEL_MAP = {
        "text": TextModel,
        "image": ImageModel,
        "video": VideoModel
    }

    def __init__(self, config_repo: ModelConfigRepository):
        """
        Initialise la factory avec un repository de configuration.

        Args:
            config_repo (ModelConfigRepository): Repository pour récupérer
                                                 les configurations des modèles.
        """
        self.config_repo = config_repo

    async def create(self, model_id: str):
        """
        Crée et retourne une instance de modèle d'IA basée sur l'ID.

        Args:
            model_id (str): Identifiant unique du modèle à créer.

        Returns:
            AIModel: Instance concrète du modèle correspondant.

        Raises:
            ModelNotFoundError: Si aucune configuration n'est trouvée pour l'ID donné.
            UnsupportedModelTypeError: Si le type de modèle n'est pas supporté.
        """
        config = await self.config_repo.get_by_id(model_id)

        if not config:
            raise ModelNotFoundError(f"Model config not found for id: {model_id}")

        model_type = config["type"]
        ModelClass = self.MODEL_MAP.get(model_type)

        if not ModelClass:
            raise UnsupportedModelTypeError(f"Unsupported model type: {model_type}")

        return ModelClass(config)
