from datetime import datetime, timezone
from typing import Any

import tiktoken
from app.connector.eden_client import EdenAIClient
from app.core.logger import get_logger
from app.crud.image_crud import ImageCRUD
from app.services.base import ServiceBase

logger = get_logger(__name__)


class ImageService(ServiceBase):
    def __init__(self, eden_client: EdenAIClient):
        super().__init__()
        self.crud = ImageCRUD()
        self.eden_client = eden_client
        self._encoding = tiktoken.get_encoding("cl100k_base")

    def _count_tokens(self, text: str) -> int:
        try:
            return len(self._encoding.encode(text))
        except (TypeError, AttributeError, ValueError) as e:
            logger.warning(f"Échec de tiktoken, repli sur le comptage de mots : {e}")
            return len(text.split())

    async def create_image(self, model_instance, prompt: str, user_email: str):
        # 1. Appelle EdenAI
        result = await self.eden_client.call_factory_model(model_instance, prompt)
        image_url = result.get("image_url")
        if not image_url:
            error_msg = f"Échec de la génération de l'image : aucun image_url dans la réponse. Réponse : {result}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        # 2. Construit le document
        image_document = {
            "prompt": prompt,
            "image_url": image_url,
            "user_email": user_email,
            "cost": result.get("cost", 0.0),
            "tokens_in": self._count_tokens(prompt),
            "modelused": model_instance.model,
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }

        # 3. Insère en base
        return self.crud.insert_image_document(image_document)

    async def get_images_by_user(self, email: str) -> list[dict[str, Any]]:
        # Enveloppe get_images_by_user du CRUD
        return await self.crud.get_images_by_user(email)

    async def delete_image_by_id(self, image_id: str, current_user) -> dict:
        image = self.crud.get_image_by_id(image_id)
        if not image:
            return {"message": "Image non trouvée", "deleted_count": 0}
        self.check_resource_access(image, current_user, "delete")
        return await self.crud.delete_image_by_id(image_id)
