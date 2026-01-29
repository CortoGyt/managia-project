from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException
from fastapi.params import Security
from dotenv import load_dotenv

# Remplacement du client Replicate par EdenAI
from app.connector.eden_client import EdenAIClient 
from app.api.dependencies import get_current_user, check_user_role
from app.models.video_model import VideoRequest, VideoResponse
from app.crud.video_crud import VideoCRUD

load_dotenv()

router = APIRouter()

# Initialisation du client EdenAI
edenai_client = EdenAIClient()
# Injection du client EdenAI dans le CRUD
video_crud = VideoCRUD(edenai_client)

@router.post("/generate-video/", response_model=VideoResponse)
async def generate_video_endpoint(
    request: VideoRequest,
    current_user=Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])

    try:
        created_at = datetime.now(timezone.utc)

        video_doc = await video_crud.create_video(
            prompt=request.prompt,
            user_email=current_user.email,
            created_at=created_at
        )

        return VideoResponse(
            id=str(video_doc["_id"]),
            prompt=video_doc["prompt"],
            video_url=video_doc["video_url"],
            created_at=video_doc["created_at"],
            generation_model=video_doc["generation_model"]
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur de génération vidéo : {str(e)}"
        )

@router.get("/user-videos/", response_model=List[VideoResponse])
async def get_user_videos(current_user=Security(get_current_user)):
    try:
        videos = await video_crud.get_videos_by_user(current_user.email)
        # On transforme le dictionnaire pour que Pydantic trouve 'id' au lieu de '_id'
        formatted_videos = []
        for v in videos:
            v["id"] = v.get("_id")
            formatted_videos.append(VideoResponse(**v))
        return formatted_videos
    except Exception as e:
        print(f"Erreur Fetch Vidéos: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/delete-video/{video_id}")
async def delete_video(video_id: str, current_user=Security(get_current_user)):
    """
    Supprime une vidéo par son identifiant.
    """
    # Note: J'ai ajouté l'utilisateur actuel pour la sécurité si besoin
    try:
        # Utilisation de l'instance globale video_crud déjà initialisée
        result = await video_crud.delete_video_by_id(video_id)
        if result.get("message") == "Video not found":
            raise HTTPException(status_code=404, detail="Vidéo non trouvée")
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))