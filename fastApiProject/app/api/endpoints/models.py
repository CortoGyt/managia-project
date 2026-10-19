from app.api.dependencies import get_current_user, require_roles
from app.core.logger import get_logger
from app.models.model_model import ModelConfigCreate
from app.services.model_service import ModelService
from fastapi import APIRouter, Security, status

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
async def get_all_active_models(current_user=Security(get_current_user)):
    return model_service.get_active_models()


@router.get("/active/{model_type}")
async def get_active_models(model_type: str, current_user=Security(get_current_user)):
    return model_service.get_active_models_by_type(model_type)
