from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException, Security
from dotenv import load_dotenv

from app.api.dependencies import get_current_user
from app.models.image_model import ImageResponse, ImageRequest 
from app.crud.image_crud import ImageCRUD
from app.connector.eden_client import EdenAIClient

# Imports Factory
from app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from app.factory.domain.factory.ai_model_factory import AIModelFactory

load_dotenv()

router = APIRouter()

# Initialisation des composants
eden_client = EdenAIClient()
image_crud = ImageCRUD(eden_client)

# Initialisation Factory
config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.post("/generate-image/", response_model=ImageResponse)
async def generate_image_endpoint(
    request: ImageRequest, 
    current_user = Security(get_current_user)
):
    try:
        # 1. La Factory crée l'instance du modèle
        model_instance = await factory.create(request.model_id) 

        # 2. Le CRUD gère l'appel et la persistance
        result = await image_crud.create_image(
            model_instance=model_instance,
            prompt=request.prompt,
            user_email=current_user.email
        )
        
        # 3. Mapping de l'identifiant pour la réponse
        result["id"] = str(result["_id"])
        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.get("/user-images/", response_model=List[ImageResponse])
async def get_user_images(current_user = Security(get_current_user)):
    """Récupère l'historique des images de l'utilisateur."""
    try:
        images = await image_crud.get_images_by_user(current_user.email)
        cleaned_images = []
        for img in images:
            # Transformation cruciale : Mongo _id -> string id
            if "_id" in img:
                img["_id"] = str(img["_id"])
            cleaned_images.append(img)
            
        return cleaned_images # FastAPI s'occupera de valider via ImageResponse
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/delete-image/{image_id}")
async def delete_image(image_id: str, current_user = Security(get_current_user)):
    """Supprime une image de la base de données."""
    try:
        result = await image_crud.delete_image_by_id(image_id)
        if result.get("message") == "Image not found":
            raise HTTPException(status_code=404, detail="Image non trouvée")
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))