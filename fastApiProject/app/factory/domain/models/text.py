from typing import Dict, Any, List
from .base import AIModel

class TextModel(AIModel):
    def build_payload(self, text: str) -> Dict[str, Any]:
        provider = self.options.get("providers", ["openai"])[0]
        return {
            "text": text,
            "max_tokens": self.options.get("max_tokens", 500),
            "providers": [provider],
            "settings": {provider: self.model}
        }