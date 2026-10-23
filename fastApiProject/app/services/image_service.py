from datetime import datetime, timezone
from typing import Any

import tiktoken
from app.connector.eden_client import EdenAIClient
from app.core.exceptions import ExternalServiceException
from app.core.logger import get_logger
from app.crud.image_crud import ImageCRUD
from app.models.consommation_model import TypeConsommation
from app.services.base import ServiceBase
from app.services.consommation_service import ConsommationService
from bson import ObjectId

logger = get_logger(__name__)


class ImageService(ServiceBase):
    def __init__(self, eden_client: EdenAIClient):
        super().__init__()
        self.crud = ImageCRUD()
        self.consommation = ConsommationService()
        self.eden_client = eden_client
        self._encoding = tiktoken.get_encoding("cl100k_base")

    def _count_tokens(self, text: str) -> int:
        try:
            return len(self._encoding.encode(text))
        except (TypeError, AttributeError, ValueError) as e:
            logger.warning(f"Échec de tiktoken, repli sur le comptage de mots : {e}")
            return len(text.split())

    async def create_image(self, model_instance, prompt: str, user_email: str, organism_id: str | None = None):
        # 1. Appelle EdenAI
        result = await self.eden_client.call_factory_model(model_instance, prompt)
        image_url = result.get("image_url")

        # Le coût est inscrit au registre dès la réponse du fournisseur, même si aucune image n'a été renvoyée
        # (une génération échouée peut avoir été facturée)
        image_id = ObjectId()
        self.consommation.enregistrer_appel(
            organism_id=organism_id,
            user_email=user_email,
            type_appel=TypeConsommation.IMAGE,
            modelused=model_instance.model,
            resultat_fournisseur=result,
            tokens_in=self._count_tokens(prompt),
            ref_collection="image_db" if image_url else None,
            ref_id=str(image_id) if image_url else None,
        )

        if not image_url:
            error_msg = f"Échec de la génération de l'image : aucun image_url dans la réponse. Réponse : {result}"
            logger.error(error_msg)
            raise ExternalServiceException("EdenAI", log_details=error_msg)

        # 2. Construit le document
        image_document = {
            "_id": image_id,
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
