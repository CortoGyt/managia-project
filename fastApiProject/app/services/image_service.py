# Caveman start image service layer. Copy prompt_service.py structure. Empty class, ready for migration.

from typing import Any, Dict, Optional, List
from fastapi import UploadFile


from fastApiProject.app.crud.image_crud import ImageCRUD
from fastApiProject.app.connector.eden_client import EdenAIClient
from fastApiProject.app.services.base import ServiceBase
from fastApiProject.app.core.logger import get_logger
from pymongo.errors import PyMongoError
import tiktoken
from datetime import datetime, timezone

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
            logger.warning(f"tiktoken failed, falling back to word count: {e}")
            return len(text.split())

    async def create_image(self, model_instance, prompt: str, user_email: str):
        # 1. Call EdenAI
        result = await self.eden_client.call_factory_model(model_instance, prompt)
        image_url = result.get("image_url")
        if not image_url:
            error_msg = f"Failed to generate image: No image_url in response. Response: {result}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        # 2. Build doc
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

        # 3. Insert DB
        return self.crud.insert_image_document(image_document)

    async def get_images_by_user(self, email: str) -> List[Dict[str, Any]]:
        # Wrap CRUD get_images_by_user
        return await self.crud.get_images_by_user(email)

    async def delete_image_by_id(self, image_id: str) -> dict:
        # Wrap CRUD delete_image_by_id
        return await self.crud.delete_image_by_id(image_id)
