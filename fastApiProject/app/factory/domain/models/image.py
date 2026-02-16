from typing import Dict, Any
from .base import AIModel

class ImageModel(AIModel):
    def build_payload(self, prompt: str) -> Dict[str, Any]:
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