from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List

class AIModel(ABC):
    """
    Classe abstraite représentant un modèle d'IA générique.

    Cette classe définit la structure de base pour tous les modèles d'IA
    (texte, image, vidéo). Chaque modèle concret doit implémenter la méthode
    `build_payload` qui transforme les données d'entrée en payload spécifique
    pour l'API EdenAI.

    Attributes:
        model (str): Nom ou identifiant du modèle (ex: "gpt-4", "dall-e-2").
        options (dict): Options spécifiques au modèle (ex: max_tokens, providers).
        endpoint (str, optional): URL de l'API EdenAI associée au modèle.
        model_path (str, optional): Chemin complet du modèle pour les images/vidéos.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le modèle avec une configuration donnée.

        Args:
            config (Dict[str, Any]): Dictionnaire de configuration contenant :
                - "model" (str) : nom du modèle
                - "options" (dict, optional) : paramètres spécifiques
                - "endpoint" (str, optional) : URL API
                - "model_path" (str, optional) : chemin pour image/video
        """
        self.model = config["model"]
        self.options = config.get("options", {})
        self.endpoint: Optional[str] = config.get("endpoint")
        self.model_path: Optional[str] = config.get("model_path")

    @abstractmethod
    def build_payload(self, input_data: Any) -> Dict[str, Any]:
        """
        Transforme les données d'entrée en payload spécifique au modèle.

        Args:
            input_data (Any): Données brutes à envoyer au modèle.

        Returns:
            Dict[str, Any]: Payload formaté prêt pour l'API EdenAI.
        """
        pass
