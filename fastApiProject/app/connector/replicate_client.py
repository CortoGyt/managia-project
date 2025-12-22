import os
from dotenv import load_dotenv
import replicate
from fastapi.concurrency import run_in_threadpool

load_dotenv()

class ReplicateClient:
    MODEL_FLUX = "black-forest-labs/flux-schnell"

    def __init__(self):
        self.api_token = os.getenv("REPLICATE_API_TOKEN")
        if not self.api_token:
            raise ValueError("REPLICATE_API_TOKEN is missing")
        self.client = replicate.Client(api_token=self.api_token)

    async def generate_image(self, prompt: str) -> str:
        if not prompt:
            raise ValueError("Prompt must not be empty.")

        try:
            # exécution bloquante dans un thread pour ne pas bloquer l'event loop
            output = await run_in_threadpool(
                self.client.run,
                self.MODEL_FLUX,
                input={"prompt": prompt}
            )

            if not output:
                raise Exception("No output received from the model.")

            # flux-schnell retourne une liste d’objets fichiers → récupérer l'URL
            return output[0].url

        except Exception as e:
            raise Exception(f"Failed to generate image: {e}")

    async def generate_video(self, prompt: str) -> str:
        """
        Génère une vidéo à partir d'un prompt donné en utilisant l'API Replicate.

        Args:
            prompt (str): Le texte descriptif pour générer la vidéo.

        Returns:
            str: L'URL ou le chemin de la vidéo générée.

        Raises:
            ValueError: Si le prompt est vide.
            Exception: Si une erreur survient lors de l'appel à l'API ou si aucune sortie n'est reçue.
        """
        if not prompt:
            raise ValueError("Prompt must not be empty.")

        try:
            # Appel à l'API Replicate pour générer l'image
            output = await replicate.async_run(
                "lucataco/animate-diff:beecf59c4aee8d81bf04f0381033dfa10dc16e845b4ae00d281e2fa377e48a9f",
                input={"prompt": prompt}
            )

            if output:
                return output
            else:
                raise Exception("No output received from the model.")
        except Exception as e:
            raise Exception(f"Failed to generate video: {e}")
