from typing import Any

from .base import AIModel


class TextModel(AIModel):

    def construire_payload(self, text: str) -> dict[str, Any]:
        """
        Construit le payload pour l'endpoint de génération de texte d'Eden AI.
        """
        return {
            "providers": self.provider,
            "text": text,
            "settings": {self.provider: self.model_path},
            "max_tokens": self.options.get("max_tokens", 500),
            "temperature": self.options.get("temperature", 0.7),
            "fallback_providers": ""
        }
