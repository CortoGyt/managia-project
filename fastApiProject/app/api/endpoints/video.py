from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, Security, BackgroundTasks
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
    background_tasks: BackgroundTasks,
    current_user = Security(get_current_user),
):
    """
    Génère une vidéo de manière asynchrone via la Factory et EdenAI.
    """
    # Vérification des permissions
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])

    try:
        # 1. Préparation du modèle via la Factory
        model_instance = await factory.create(request.model_id)
            
        # 2. Création de la vidéo en base (Statut PENDING)
        # Cette étape est très rapide (quelques millisecondes)
        video_doc = await video_crud.create_pending_video(
            model_instance=model_instance,
            prompt=request.prompt,
            user_email=current_user.email
        )
        
        # 3. ON LANCE LA TÂCHE DE FOND
        # FastAPI va répondre "OK" à l'utilisateur et CONTINUER d'exécuter cette fonction
        background_tasks.add_task(
            video_crud.update_video_after_polling,
            video_doc["_id"],
            video_doc["public_id"],
            model_instance.provider
        )
        
        # 4. Mapping pour le retour immédiat (Pydantic attend 'id')
        video_doc["id"] = str(video_doc["_id"])
        return video_doc
            
    except Exception as e:
        print(f"Erreur lors du lancement de la vidéo : {e}")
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