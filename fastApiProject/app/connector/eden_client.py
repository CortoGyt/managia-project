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
    
    TEXT_PROVIDERS = {
    "openai", "mistral", "google"
    }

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
        max_tokens: int = 100,
        providers: Optional[List[str]] = None
    ) -> dict:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt must not be empty.")

        providers = providers or ["openai"]

        for provider in providers:
            if provider not in self.TEXT_PROVIDERS:
                raise ValueError(f"Invalid EdenAI text provider: {provider}")

        payload = {
            "text": prompt,
            "max_tokens": max_tokens,
            "providers": providers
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
        provider = providers[0]

        if provider not in data:
            raise Exception(f"Provider '{provider}' not found in EdenAI response")

        result = data[provider]

        return {
            "provider": provider,
            "generated_text": result.get("generated_text", ""),
            "cost": float(result.get("cost", 0)),
        }
    async def generate_image(
        self,
        prompt: str,
        model_path: str,
        resolution: str,
        num_images: int = 1
    ) -> dict:
        """
        Génère des images via EdenAI, compatible avec OpenAI (DALL·E 2).
        """
        model_path = settings.EDEN_IMAGE_MODEL_DEFAULT
        resolution = settings.EDEN_IMAGE_RESOLUTION_DEFAULT 
        if not prompt or not prompt.strip():
            raise ValueError("Prompt must not be empty.")

        if num_images < 1:
            raise ValueError("num_images must be >= 1")

        payload = {
            "model": model_path,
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

        # ✅ Pour OpenAI via EdenAI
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
