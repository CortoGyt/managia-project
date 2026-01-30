from typing import Dict, Any
from .base import AIModel

class ImageModel(AIModel):
    def build_payload(self, prompt: str) -> Dict[str, Any]:
            """
            Construit le payload plat requis par Eden AI pour la génération d'image.
            """
            # 1. Champs de base obligatoires
            payload = {
                "providers": self.provider,
                "text": prompt,  # Eden AI attend 'text' pour l'image
                "resolution": self.options.get("resolution", "1024x1024"),
            }

            # 2. Ajout du model technique si présent
            if self.model_path:
                payload["settings"] = {
                    self.provider: {
                        "model": self.model_path
                    }
                }

            # 3. Injection de toutes les autres options présentes dans MongoDB (ex: quality, style)
            if self.options:
                payload.update(self.options)

            return payload