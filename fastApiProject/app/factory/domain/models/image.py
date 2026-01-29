from typing import Dict, Any
from .base import AIModel

class ImageModel(AIModel):
    def build_payload(self, prompt: str) -> Dict[str, Any]:
        # On extrait le provider depuis model_path (ex: "openai/dall-e-3" -> "openai")
        provider = self.model_path.split('/')[0] if self.model_path else "openai"
        
        return {
            "providers": provider,
            "model": self.model_path,
            "input": {
                "text": prompt,
                "resolution": self.options.get("resolution", "1024x1024")
            }
        }