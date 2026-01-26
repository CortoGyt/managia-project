from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, HTTPException
from fastapi.params import Security
from dotenv import load_dotenv

from app.api.dependencies import get_current_user, check_user_role
from app.models.image_model import ImageRequest, ImageResponse
from app.crud.image_crud import ImageCRUD
from app.connector.eden_client import EdenAIClient
from app.core.config import settings

load_dotenv()

router = APIRouter()
eden_client = EdenAIClient()
image_crud = ImageCRUD(eden_client)

@router.post("/generate-image/", response_model=ImageResponse)
async def generate_image_endpoint(
    request: ImageRequest,
    current_user=Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    model_path = settings.EDEN_IMAGE_MODEL_DEFAULT
    resolution = settings.EDEN_IMAGE_RESOLUTION_DEFAULT 
    try:
        created_at = datetime.now(timezone.utc)

        # Utilisation de SDXL pour l'image
        image_record = await image_crud.create_image(
            prompt=request.prompt,
            user_email=current_user.email,
            created_at=created_at,
            model_path=model_path
        )

        return ImageResponse(
            id=image_record["image_id"],
            prompt=image_record["prompt"],
            image_url=image_record["image_url"],
            user_email=image_record["user_email"],
            cost=image_record["cost"],
            created_at=image_record["created_at"]
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user-images/", response_model=List[ImageResponse])
async def get_user_images(current_user=Security(get_current_user)):
    try:
        images = await image_crud.get_images_by_user(current_user.email)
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
