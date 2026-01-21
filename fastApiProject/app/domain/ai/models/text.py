from .base import AIModel
from typing import Dict, Any, List

class TextModel(AIModel):
    """
    Modèle textuel pour EdenAI.

    Transforme un texte brut en payload pour l'API de génération de texte.
    Permet de définir dynamiquement le provider (ex: "openai").
    """

    def build_payload(self, text: str) -> Dict[str, Any]:
        """
        Crée le payload pour un modèle textuel.

        Args:
            text (str): Texte à traiter.

        Returns:
            Dict[str, Any]: Payload avec :
                - "text" : texte d'entrée
                - "max_tokens" : nombre de tokens max (optionnel)
                - "providers" : liste de providers à utiliser
        """
        return {
            "text": text,
            "max_tokens": self.options.get("max_tokens", 100),
            "providers": self.options.get("providers", ["openai"]),
        }
