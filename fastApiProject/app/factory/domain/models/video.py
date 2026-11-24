from typing import Any

from .base import AIModel


class VideoModel(AIModel):

    def construire_payload(self, prompt: str) -> dict[str, Any]:
        """
        Construit le payload pour l'endpoint asynchrone d'Eden AI.
        Note: Le provider est passé dans une liste et les settings utilisent le model_path.
        """
        return {
                "providers": [self.provider],
                "text": prompt,
                "settings": {self.provider: self.model_path}, # Ex: {"amazon": "nova-reel-v1:0"}
                "resolution": self.options.get("resolution", "1280x720"),
                "duration_sec": self.options.get("duration_sec", 5),
                "fps": self.options.get("fps", 24)
            }
