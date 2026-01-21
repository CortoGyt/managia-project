from .base import AIModel
from typing import Dict

class ImageModel(AIModel):
    """
    Modèle image pour EdenAI.

    Transforme un prompt textuel en payload pour l'API de génération d'images.
    Le modèle et le provider peuvent être définis dynamiquement via `model_path`.
    """

    def build_payload(self, prompt: str, size: str = "1024x1024", num_images: int = 1) -> Dict[str, Any]:
        """
        Crée le payload pour générer une image.

        Args:
            prompt (str): Texte décrivant l'image.
            size (str, optional): Résolution de l'image. Defaults to "1024x1024".
            num_images (int, optional): Nombre d'images à générer. Defaults to 1.

        Returns:
            Dict[str, Any]: Payload avec :
                - "model" : chemin complet du modèle
                - "input" : dict contenant texte et résolution
                - "num_images" : nombre d'images
        """
        return {
            "model": self.model_path or f"image/generation/openai/{self.model}",
            "input": {"text": prompt, "resolution": size},
            "num_images": num_images
        }
