from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, Security, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from fastApiProject.app.api.dependencies import get_current_user, require_roles, validate_model_allowed
from fastApiProject.app.models.image_model import ImageResponse, ImageRequest
from fastApiProject.app.services.image_service import ImageService
from fastApiProject.app.connector.eden_client import EdenAIClient
from fastApiProject.app.core.rate_limit import RATE_LIMIT_DATA_OPS
from fastApiProject.app.core.logger import get_logger

# Imports Factory
from fastApiProject.app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from fastApiProject.app.factory.domain.factory.ai_model_factory import AIModelFactory

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
logger = get_logger(__name__)

# Initialisation des composants

eden_client = EdenAIClient()
image_service = ImageService(eden_client)

# Initialisation Factory
config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.post("/generate-image/", response_model=ImageResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def generate_image_endpoint(
    request: Request,
    body: ImageRequest,
    current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Génère une nouvelle image via une IA spécifiée et enregistre le résultat.

    Cette route utilise une Factory pour instancier dynamiquement le modèle
    correspondant au 'model_id' fourni, puis délègue la génération à EdenAI
    tout en sauvegardant les métadonnées en base.

    Args:
        request (ImageRequest): Objet contenant le prompt et l'identifiant du modèle d'IA.
        current_user (User): L'utilisateur authentifié récupéré via le jeton de sécurité.

    Raises:
        HTTPException: Si le modèle spécifié est introuvable ou si l'appel à l'API de génération échoue.
        HTTPException: En cas d'erreur de communication avec la base de données.

    Returns:
        ImageResponse: Un objet contenant l'URL de l'image, les métadonnées et l'identifiant unique.
    """
    try:
        # Validate model is allowed for this org
        validate_model_allowed(request, body.model_id)

        # 1. La Factory crée l'instance du modèle
        model_instance = await factory.create(body.model_id)
        # 2. Service gère la génération et la persistance
        result = await image_service.create_image(
            model_instance=model_instance,
            prompt=body.prompt,
            user_email=current_user.email
        )
        # 3. Mapping de l'identifiant pour la réponse
        result["id"] = str(result["_id"])
        return result
    except HTTPException:
        # Re-raise HTTP exceptions (403, 404, etc.) as-is
        raise
    except Exception as e:
        logger.error(f"Error generating image: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while generating the image")

@router.get("/user-images/", response_model=List[ImageResponse])
async def get_user_images(current_user = Security(get_current_user)):
    """
    Récupère l'historique complet des images générées par l'utilisateur connecté.

    Args:
        current_user (User): L'utilisateur authentifié (injecté par Security).

    Raises:
        HTTPException: Si une erreur survient lors de la récupération des documents MongoDB.

    Returns:
        List[ImageResponse]: Une liste d'objets représentant chaque image (URL, date, paramètres).
    """
    try:
        images = await image_service.get_images_by_user(current_user.email)
        cleaned_images = []
        for img in images:
            # Transformation cruciale : Mongo _id -> string id
            if "_id" in img:
                img["_id"] = str(img["_id"])
            cleaned_images.append(img)
        return cleaned_images
    except Exception as e:
        logger.error(f"Error fetching user images: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching images")

@router.delete("/delete-image/{image_id}")
async def delete_image(image_id: str, current_user = Security(get_current_user)):
    """
    Supprime une image spécifique de la base de données.

    Args:
        image_id (str): L'identifiant MongoDB de l'image à supprimer.
        current_user (User): L'utilisateur authentifié demandant la suppression.

    Raises:
        HTTPException: Si l'image n'est pas trouvée (404).
        HTTPException: Si une erreur survient lors de la suppression en base de données.

    Returns:
        dict: Un message confirmant le succès de l'opération ou le nombre de documents supprimés.
    """
    try:
        result = await image_service.delete_image_by_id(image_id)
        if result.get("message") == "Image not found":
            raise HTTPException(status_code=404, detail="Image non trouvée")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting image: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while deleting the image")
