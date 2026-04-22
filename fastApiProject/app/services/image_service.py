# Caveman start image service layer. Copy prompt_service.py structure. Empty class, ready for migration.

from typing import Any, Dict, Optional, List
from fastapi import UploadFile

from app.crud.image_crud import ImageCRUD
from app.connector.eden_client import EdenAIClient
from app.core.logger import get_logger

logger = get_logger(__name__)


class ImageService:
    def __init__(self, eden_client: EdenAIClient):
        self.crud = ImageCRUD(eden_client)
        self.eden_client = eden_client

    async def create_image(self, model_instance, prompt: str, user_email: str):
        # Wrap CRUD create_image
        return await self.crud.create_image(
            model_instance=model_instance,
            prompt=prompt,
            user_email=user_email
        )

    async def get_images_by_user(self, email: str) -> List[Dict[str, Any]]:
        # Wrap CRUD get_images_by_user
        return await self.crud.get_images_by_user(email)

    async def delete_image_by_id(self, image_id: str) -> dict:
        # Wrap CRUD delete_image_by_id
        return await self.crud.delete_image_by_id(image_id)
