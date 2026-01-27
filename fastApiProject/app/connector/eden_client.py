import os
from typing import List, Optional
from app.core.config import settings
import httpx
from dotenv import load_dotenv

load_dotenv()

EDEN_API_KEY = os.getenv("EDEN_API_KEY")


class EdenAIClient:
    """
    Client pour interagir avec l'API Eden AI.

    Gère la génération de texte, d'images et de vidéos.
    Les endpoints pour texte et v3/universal-ai sont statiques,
    mais le provider ou le modèle utilisé peut être choisi dynamiquement.
    """

    @property
    def _headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
            }
    # URL statique pour génération universelle (images, vidéos)
    UNIVERSAL_BASE_URL = "https://api.edenai.run/v3/universal-ai"

    # URL statique pour génération de texte
    TEXT_BASE_URL = "https://api.edenai.run/v2/text/generation"

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialise le client EdenAI.

        Args:
            api_key (str, optional): Clé API EdenAI. Si None, prendra EDEN_API_KEY env.
        """
        self.api_key = api_key or EDEN_API_KEY
        if not self.api_key:
            raise ValueError("EdenAI API key is required.")

    async def call_text_generation(
        self,
        prompt: str,
        provider: str,
        selected_model: str,
        max_tokens: int = 500
    ) -> dict:

        payload = {
            "text": prompt,
            "max_tokens": max_tokens,
            "providers": [provider],
            "settings": {provider: selected_model}
        }

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                self.TEXT_BASE_URL,
                headers=self._headers,
                json=payload
            )
        if response.status_code != 200:
            raise Exception(f"Eden AI API error ({response.status_code}): {response.text}")

        data = response.json()
        
        if provider not in data:
            raise Exception(f"Provider '{provider}' not found in EdenAI response")

        result = data[provider]
        
        # Si le provider renvoie un statut "fail" au lieu de crash l'API
        if result.get("status") == "fail":
            error_msg = result.get("error", {}).get("message", "Unknown provider error")
            raise Exception(f"EdenAI Provider Error ({provider}): {error_msg}")
        
        return {
            "provider": provider,
            "model_used": selected_model,
            "generated_text": result.get("generated_text", ""),
            "cost": float(result.get("cost", 0)),
        }
        
    async def generate_image(
        self,
        prompt: str,
        model_path: str, # Reçu depuis le CRUD
        resolution: str, # Reçu depuis l'endpoint
        num_images: int = 1
    ) -> dict:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt must not be empty.")

        payload = {
            "model": model_path, # Sera "dalle3"
            "input": {"text": prompt, "resolution": resolution},
            "num_images": num_images
        }

        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                self.UNIVERSAL_BASE_URL,
                headers=self._headers,
                json=payload
            )

        if response.status_code != 200:
            raise Exception(f"Eden AI API error: {response.text}")

        data = response.json()

        # Pour OpenAI via EdenAI
        output_items = data.get("output", {}).get("items", [])
        if not output_items:
            raise Exception(f"No images generated. Response: {data}")

        # extraire les URLs ou base64
        images = [item.get("image") for item in output_items if item.get("image")]
        if not images:
            raise Exception(f"No images found in output items. Response: {data}")

        cost = float(data.get("cost", 0))

        return {"image_urls": images, "cost": cost}


    async def generate_video(
        self,
        prompt: str,
        model_path: str
    ) -> dict:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt must not be empty.")

        payload = {
            "model": model_path,
            "input": {
                "text": prompt.strip()
            }
        }

        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(
                self.UNIVERSAL_BASE_URL,
                headers=self._headers,
                json=payload
            )

        if response.status_code != 200:
            raise Exception(f"Eden AI API error ({response.status_code}): {response.text}")

        data = response.json()

        result = next(
            (v for v in data.values()
            if isinstance(v, dict) and "generated_videos" in v), None
        )

        videos = result.get("generated_videos", [])

        if not videos:
            raise Exception("No video generated by Eden AI.")

        return {
            "video_urls": videos,
            "cost": float(result.get("cost", 0))
        }
