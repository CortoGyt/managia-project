from typing import Dict, Any
from .base import AIModel

class VideoModel(AIModel):
    def build_payload(self, prompt: str) -> Dict[str, Any]:
        # Le provider est le premier segment du path (ex: "amazon/nova-reel")
        provider = self.model_path.split('/')[0] if self.model_path else "amazon"
        
        return {
            "providers": [provider],
            "text": prompt,
            "settings": {provider: self.model} # Ici self.model est l'ID technique (ex: amazon.nova-reel-v1:0)
        }