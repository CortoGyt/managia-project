from typing import Dict, Any
from .base import AIModel

class ImageModel(AIModel):
    """
    Spécialisation du modèle IA pour la génération d'images.
    
    Cette classe gère la construction du payload spécifique aux APIs de génération
    d'images en fusionnant la configuration de base, le chemin du modèle technique
    et les options personnalisées.
    """

    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Construit le dictionnaire de données (payload) à envoyer à l'API de génération d'images.

        Args:
            prompt (str): La description textuelle de l'image à générer.

        Raises:
            KeyError: Si des options obligatoires sont manquantes dans la configuration du modèle.

        Returns:
            dict: Le payload complet structuré avec les providers, la résolution, le prompt 
                  et les paramètres spécifiques au modèle.
        """
        # Configuration de base
        payload = {
            "providers": self.provider,
            "text": prompt,
            "resolution": self.options.get("resolution", "1024x1024"),
        }

        # Paramètres spécifiques au modèle technique
        if self.model_path:
            payload["settings"] = {
                self.provider: {
                    "model": self.model_path
                }
            }

        # Fusion des options supplémentaires stockées en base
        if self.options:
            for key, value in self.options.items():
                if key != "resolution":
                    payload[key] = value

        return payload