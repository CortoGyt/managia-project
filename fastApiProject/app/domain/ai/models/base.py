from abc import ABC, abstractmethod
from typing import Any, Dict

class AIModel(ABC):
    """
    Classe abstraite représentant un modèle d'IA générique.

    Chaque modèle doit fournir une méthode `build_payload` qui transforme 
    les données d'entrée en un format utilisable par le modèle spécifique.

    Attributes:
        model (str): Le nom ou identifiant du modèle.
        options (dict): Options supplémentaires spécifiques au modèle.
    """
    def __init__(self, config: Dict[str, Any]):
        """
        Initialise le modèle avec une configuration donnée.

        Args:
            config (Dict[str, Any]): Dictionnaire contenant au moins la clé "model".
                                     La clé optionnelle "options" peut contenir 
                                     des paramètres supplémentaires.
        """
        self.model = config["model"]
        self.options = config.get("options", {})

    @abstractmethod
    def build_payload(self, input_data: Any) -> Dict[str, Any]:
        """
        Transforme les données d'entrée en payload spécifique au modèle.

        Args:
            input_data (Any): Données brutes à envoyer au modèle.

        Returns:
            Dict[str, Any]: Payload formaté prêt pour l'IA.
        """
        pass
