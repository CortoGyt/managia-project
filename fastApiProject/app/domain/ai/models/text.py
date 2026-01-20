from .base import AIModel

class TextModel(AIModel):
    """
    Implémentation concrète d'un modèle textuel.

    Cette classe transforme du texte brut en payload formaté pour les modèles
    textuels, en incluant le type, le nom du modèle et les options spécifiques.
    """
    def build_payload(self, text: str) -> dict:
        """
        Crée le payload pour un modèle de type texte.

        Args:
            text (str): Texte brut à traiter par le modèle.

        Returns:
            dict: Payload formaté contenant le type, le modèle, le texte et les options.
        """
        return {
            "type": "text",
            "model": self.model,
            "text": text,
            "options": self.options
        }
