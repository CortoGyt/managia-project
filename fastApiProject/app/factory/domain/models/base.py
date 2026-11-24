from abc import ABC, abstractmethod
from typing import Any

from app.factory.domain.exceptions import ModelConfigurationError


class AIModel(ABC):
    """
    Classe abstraite représentant un modèle d'IA générique.

    Cette classe définit la structure de base pour tous les modèles d'IA
    (texte, image, vidéo). Chaque modèle concret doit implémenter la méthode
    `construire_payload` qui transforme les données d'entrée en payload spécifique
    pour l'API EdenAI.

    Attributes:
        model (str): Nom ou identifiant du modèle (ex: "gpt-4", "dall-e-2").
        options (dict): Options spécifiques au modèle (ex: max_tokens, providers).
        endpoint (str, optional): URL de l'API EdenAI associée au modèle.
        model_path (str, optional): Chemin complet du modèle pour les images/vidéos.
    """

    def __init__(self, config: dict[str, Any]):
        """
        Initialise le modèle avec une configuration donnée.

        Args:
            config (Dict[str, Any]): Dictionnaire de configuration contenant :
                - "model" (str) : nom du modèle
                - "options" (dict, optional) : paramètres spécifiques
                - "endpoint" (str, optional) : URL API
                - "model_path" (str, optional) : chemin pour image/video
        """
        try:
            self.model = config["model_id"]
            self.endpoint = config["endpoint"]
            self.model_path = config["model_path"]
            self._db_provider = config.get("provider")
        except KeyError as e:
            raise ModelConfigurationError(config.get("model_id"), str(e).strip("'\"")) from e

        self.options = config.get("options") if isinstance(config.get("options"), dict) else {}

    @property
    def provider(self) -> str:
        """Priorité au champ 'provider' de la base de données."""
        if hasattr(self, '_db_provider') and self._db_provider:
            return self._db_provider

        # Secours : l'ancien système de split au cas où
        if self.model_path and '/' in self.model_path:
            return self.model_path.split('/')[0]

        return "openai"

    @abstractmethod
    def construire_payload(self, input_data: Any) -> dict[str, Any]:
        """
        Transforme les données d'entrée en payload spécifique au modèle.

        Args:
            input_data (Any): Données brutes à envoyer au modèle.

        Returns:
            Dict[str, Any]: Payload formaté prêt pour l'API EdenAI.
        """
