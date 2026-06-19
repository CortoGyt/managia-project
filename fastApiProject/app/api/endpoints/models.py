from fastapi import APIRouter, HTTPException, status, Security

from fastApiProject.app.api.dependencies import require_roles
from fastApiProject.app.models.model_model import ModelConfigCreate
from fastApiProject.app.services.model_service import ModelService
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()
model_service = ModelService()


@router.post("/", status_code=status.HTTP_201_CREATED)
async def add_new_model(config: ModelConfigCreate, current_user=Security(require_roles("SuperAdmin"))):
    inserted_id = await model_service.create_model(config.model_dump())
    return {"message": "Modèle configuré avec succès", "id": inserted_id}


@router.get("/")
async def get_all_models(current_user=Security(require_roles("SuperAdmin", "Admin"))):
    return await model_service.get_all_models()


@router.get("/active")
async def get_all_active_models():
    try:
        return model_service.get_active_models()
    except Exception as e:
        logger.error(f"Error fetching active models: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching models")


@router.get("/active/{model_type}")
async def get_active_models(model_type: str):
    try:
        return model_service.get_active_models_by_type(model_type)
    except Exception as e:
        logger.error(f"Error fetching active models by type: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching models")
