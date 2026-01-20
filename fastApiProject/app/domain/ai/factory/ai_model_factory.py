from domain.ai.models.text import TextModel
from domain.ai.models.image import ImageModel
from domain.ai.models.video import VideoModel
from domain.ai.exception import ModelNotFoundError, UnsupportedModelTypeError

class AIModelFactory:
    """
    Factory pour créer des instances de modèles d'IA à partir d'une configuration.

    Cette factory utilise un repository de configuration pour récupérer les 
    paramètres nécessaires et instancie le modèle correspondant au type.
    """
    def __init__(self, config_repo):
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

        if model_type == "text":
            return TextModel(config)
        elif model_type == "image":
            return ImageModel(config)
        elif model_type == "video":
            return VideoModel(config)

        raise UnsupportedModelTypeError(f"Unsupported model type: {model_type}")
