from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Security, BackgroundTasks, Query, Request, Body
from slowapi import Limiter
from slowapi.util import get_remote_address

from fastApiProject.app.api.dependencies import get_current_user, require_roles, validate_model_allowed
from fastApiProject.app.core.rate_limit import RATE_LIMIT_DATA_OPS
from fastApiProject.app.models.video_model import VideoRequest, VideoResponse
from fastApiProject.app.services.video_service import VideoService
from fastApiProject.app.connector.eden_client import EdenAIClient
from fastApiProject.app.core.logger import get_logger

# Imports Factory
from fastApiProject.app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from fastApiProject.app.factory.domain.factory.ai_model_factory import AIModelFactory

logger = get_logger(__name__)
router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

# Initialisation des composants

edenai_client = EdenAIClient()
video_service = VideoService(edenai_client)

# Initialisation Factory
config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.get("/", response_model=List[VideoResponse])
async def get_videos(
    user_email: Optional[str] = Query(None),
    sort: Optional[str] = Query("created_at"),
    current_user = Security(get_current_user)
):
    """
    Récupère la liste des vidéos avec filtrage optionnel.

    Args:
        user_email (str, optional): Filtrer les vidéos par email utilisateur.
        sort (str, optional): Sort direction - 'asc' or 'desc' (default: 'desc'). Always sorts by created_at.
        current_user: L'utilisateur authentifié.

    Returns:
        List[VideoResponse]: Liste des vidéos correspondant aux critères.
    """
    try:
        # Interpret sort parameter: 'asc'/'desc' or any other value defaults to 'desc'
        # The sort parameter was previously used as field name, now it's direction
        sort_field = "created_at"  # Always sort by created_at
        sort_direction = "desc"  # Default to descending (newest first)

        if sort and sort.lower() == "asc":
            sort_direction = "asc"

        videos = await video_service.get_all_videos(
            user_email=user_email,
            sort_by=sort_field,
            sort_direction=sort_direction
        )
        for v in videos:
            v["id"] = str(v.get("_id"))
        return videos
    except Exception as e:
        logger.error(f"Error fetching videos: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching videos")

@router.post("/generate-video/", response_model=VideoResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def generate_video_endpoint(
    request: Request,
    body: VideoRequest = Body(...),
    background_tasks: BackgroundTasks = None,
    current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé")),
):
    """
    Lance la génération d'une vidéo de manière asynchrone.

    Cette route initialise une tâche de génération vidéo. Comme la création de vidéo
    est un processus long (souvent plusieurs minutes), elle utilise un système de
    tâches de fond (BackgroundTasks) pour effectuer le 'polling' (vérification d'état)
    pendant que l'utilisateur reçoit une réponse immédiate avec un statut 'PENDING'.



    Args:
        request (VideoRequest): Contient le prompt et l'ID du modèle de génération vidéo.
        background_tasks (BackgroundTasks): Gestionnaire FastAPI pour lancer la tâche de polling.
        current_user (User): L'utilisateur authentifié (SuperAdmin, Formateur ou Formé).

    Raises:
        HTTPException: Si le rôle utilisateur est insuffisant (403).
        HTTPException: En cas d'erreur lors de l'initialisation de la tâche ou de l'appel API (500).

    Returns:
        VideoResponse: Un objet incluant l'ID de la tâche et le statut initial 'PENDING'.
    """
    try:
        # Validate model is allowed for this org
        validate_model_allowed(request, body.model_id)

        # 1. Préparation du modèle via la Factory
        model_instance = await factory.create(body.model_id)

        # 2. Création de la vidéo en base (Statut PENDING)
        video_doc = await video_service.create_pending_video(
            model_instance=model_instance,
            prompt=body.prompt,
            user_email=current_user.email
        )
        if background_tasks:
            background_tasks.add_task(
                video_service.update_video_after_polling,
                video_doc["_id"],
                video_doc["public_id"],
                model_instance.provider
            )

        # 4. Mapping pour le retour immédiat (Pydantic attend 'id')
        video_doc["id"] = str(video_doc["_id"])
        return video_doc

    except HTTPException:
        # Re-raise HTTP exceptions (403, 404, etc.) as-is
        raise
    except Exception as e:
        logger.error(f"Erreur lors du lancement de la vidéo : {e}")
        raise HTTPException(status_code=500, detail="An error occurred while generating the video")

@router.get("/user-videos/", response_model=List[VideoResponse])
async def get_user_videos(current_user = Security(get_current_user)):
    """
    Récupère l'historique des vidéos générées par l'utilisateur connecté.

    Args:
        current_user (User): L'utilisateur authentifié.

    Returns:
        List[VideoResponse]: Liste des documents vidéo incluant les URLs et les statuts (PENDING, SUCCEEDED, FAILED).
    """
    try:
        videos = await video_service.get_videos_by_user(current_user.email)
        for v in videos:
            v["id"] = v.get("_id")
        return videos
    except Exception as e:
        logger.error(f"Error fetching user videos: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching videos")

@router.delete("/delete-video/{video_id}")
async def delete_video(video_id: str, current_user = Security(get_current_user)):
    """
    Supprime une vidéo de la base de données.

    Args:
        video_id (str): L'identifiant unique de la vidéo à supprimer.
        current_user (User): L'utilisateur authentifié.

    Raises:
        HTTPException: Si la vidéo n'est pas trouvée (404).

    Returns:
        dict: Confirmation du succès de la suppression.
    """
    try:
        result = await video_service.delete_video_by_id(video_id)
        if result.get("message") == "Video not found":
            raise HTTPException(status_code=404, detail="Vidéo non trouvée")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting video: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while deleting the video")
