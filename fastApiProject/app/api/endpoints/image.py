from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, Security
from dotenv import load_dotenv

from app.api.dependencies import get_current_user

from app.models.image_model import ImageResponse, ImageRequest 
from app.crud.model_crud import ModelCRUD
from app.crud.image_crud import ImageCRUD
from app.connector.eden_client import EdenAIClient

# factory
from app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from app.factory.domain.factory.ai_model_factory import AIModelFactory

load_dotenv()

router = APIRouter()
eden_client = EdenAIClient()
image_crud = ImageCRUD(eden_client)
model_crud = ModelCRUD()

config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.post("/generate-image/")
async def generate_image_endpoint(request: ImageRequest, current_user=Security(get_current_user)):
    # 1. On récupère le modèle dynamiquement
    # Admettons que tu passes "openai/dall-e-3" ou un ID personnalisé
    model_instance = await factory.create(request.model_id) 

    # 2. On appelle EdenAI via la nouvelle méthode
    eden_data = await eden_client.call_factory_model(model_instance, request.prompt)
    
    # Synchrone -> pas await
    model_config = model_crud.get_model_config(provider=provider, model_type="image")
    
    if not model_config:
        # Fallback pour éviter l'erreur si la DB n'est pas encore prête
        model_id = "dall-e-3" 
    else:
        model_id = model_config["model_id"]

    try:
        # 2. ON APPELLE LA MÉTHODE DU CRUD
        # Cette méthode fait TOUT : EdenAI + ImgBB + MongoDB
        result = await image_crud.create_image(
            prompt=request.prompt,
            user_email=current_user.email,
            created_at=datetime.now(timezone.utc),
            model_path=model_config["model_id"] # On passe l'ID de la DB
        )
        
        return result

    except Exception as e:
        print(f"DEBUG ERROR IMAGE: {e}") 
        raise HTTPException(status_code=500, detail=str(e))
    
@router.get("/user-images/", response_model=List[ImageResponse])
async def get_user_images(current_user=Security(get_current_user)):
    try:
        images = image_crud.get_images_by_user(current_user.email)
        return [ImageResponse(**image) for image in images]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/delete-image/{image_id}")
async def delete_image(image_id: str):
    try:
        result = await image_crud.delete_image_by_id(image_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
