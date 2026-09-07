from typing import Any, Dict, Optional, List
from fastapi import UploadFile, HTTPException


from app.crud.image_crud import ImageCRUD
from app.connector.eden_client import EdenAIClient
from app.services.base import ServiceBase
from app.core.logger import get_logger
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

    def _check_media_access(self, resource: dict, current_user, action: str = "access") -> None:
        """
        Raise 403 if current_user cannot perform action on this image.
        SuperAdmin: bypass entirely.
        Admin: allowed only if the resource owner is in the same organization.
        Everyone else: owner only (resource["user_email"] == current_user.email).
        """
        if not current_user:
            raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

        owner_email = resource.get("user_email")
        if owner_email == current_user.email:
            return

        roles = current_user.roles or []
        if "SuperAdmin" in roles:
            return

        if "Admin" in roles:
            from app.crud.users_crud import UserCRUD
            owner = UserCRUD().get_user_by_email(owner_email)
            owner_org = owner.get("organism_id") if owner else None
            if owner_org and str(owner_org) == str(current_user.organism_id):
                return
            raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

        raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

    async def delete_image_by_id(self, image_id: str, current_user) -> dict:
        image = self.crud.get_image_by_id(image_id)
        if not image:
            return {"message": "Image not found", "deleted_count": 0}
        self._check_media_access(image, current_user, "delete")
        return await self.crud.delete_image_by_id(image_id)
