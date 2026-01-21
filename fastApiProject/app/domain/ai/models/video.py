from .base import AIModel
from typing import Dict

class VideoModel(AIModel):
    """
    Modèle vidéo pour EdenAI.

    Transforme un prompt textuel en payload pour l'API de génération de vidéos.
    Le modèle et le provider peuvent être définis dynamiquement via `model_path`.
    """

    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Crée le payload pour générer une vidéo.

        Args:
            prompt (str): Texte décrivant la vidéo.

        Returns:
            Dict[str, Any]: Payload avec :
                - "providers" : liste contenant le chemin complet du modèle
                - "input" : dict contenant le texte
        """
        return {
            "providers": [self.model_path or f"video/generation/openai/{self.model}"],
            "input": {"text": prompt}
        }
