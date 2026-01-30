from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, Security
from dotenv import load_dotenv

from app.api.dependencies import get_current_user, check_user_role
from app.models.video_model import VideoRequest, VideoResponse
from app.crud.video_crud import VideoCRUD
from app.connector.eden_client import EdenAIClient

# Imports Factory
from app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from app.factory.domain.factory.ai_model_factory import AIModelFactory

load_dotenv()

router = APIRouter()

# Initialisation des composants
edenai_client = EdenAIClient()
video_crud = VideoCRUD(edenai_client)

# Initialisation Factory
config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.post("/generate-video/", response_model=VideoResponse)
async def generate_video_endpoint(
    request: VideoRequest,
    current_user = Security(get_current_user)
):
    """
    Génère une vidéo de manière asynchrone via la Factory et EdenAI.
    """
    # Vérification des permissions
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])

    try:
        # 1. Création de l'instance via la Factory (ex: "amazon/nova-reel")
        model_instance = await factory.create(request.model_id)
            
        # 2. Le CRUD gère le lancement du job, le polling et l'enregistrement
        video_doc = await video_crud.create_video(
            model_instance=model_instance,
            prompt=request.prompt,
            user_email=current_user.email,
            created_at=datetime.now(timezone.utc)
        )
        
        # Mapping pour Pydantic
        video_doc["id"] = video_doc["_id"]
        return video_doc
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-videos/", response_model=List[VideoResponse])
async def get_user_videos(current_user = Security(get_current_user)):
    """Récupère l'historique des vidéos de l'utilisateur."""
    try:
        videos = await video_crud.get_videos_by_user(current_user.email)
        # Transformation simplifiée : mapping de _id vers id
        for v in videos:
            v["id"] = v.get("_id")
        return videos
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/delete-video/{video_id}")
async def delete_video(video_id: str, current_user = Security(get_current_user)):
    """Supprime une vidéo de la base de données."""
    try:
        result = await video_crud.delete_video_by_id(video_id)
        if result.get("message") == "Video not found":
            raise HTTPException(status_code=404, detail="Vidéo non trouvée")
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))