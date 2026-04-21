from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Security, UploadFile, Form, Query
from app.api.dependencies import require_roles
from app.core.logger import get_logger
from app.crud.prompt_crud import PromptCRUD
from app.services.prompt_service import PromptService
from app.models.prompt_model import PromptDisplay, PromptUpdate, ComparisonDisplay
from app.connector.eden_client import EdenAIClient
from app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from app.factory.domain.factory.ai_model_factory import AIModelFactory

router = APIRouter()
logger = get_logger(__name__)

# Initialization
eden_client = EdenAIClient(api_key="YOUR_API_KEY") # Ensure API Key is passed
prompt_crud = PromptCRUD(eden_client)
prompt_service = PromptService(eden_client)
factory = AIModelFactory(MongoModelConfigRepository())

@router.post("/create_prompt/{model_id}", response_model=PromptDisplay, status_code=status.HTTP_201_CREATED)
async def create_prompt_endpoint(
    model_id: str,
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    try:
        model_instance = await factory.create(model_id)
        new_prompt = await prompt_crud.create_prompt(
            model_instance=model_instance,
            user_prompt=user_prompt,
            user_email=current_user.email,
            page=page,
            file=file
        )
        return new_prompt
    except Exception as e:
        logger.error(f"Error creating prompt: {e}")
        raise HTTPException(status_code=500, detail="Internal Server Error")

@router.get("/list_prompt_user", response_model=List[PromptDisplay])
async def list_prompts_user(current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    return await prompt_service.list_prompts_user(current_user.email)

@router.get("/{id}", response_model=PromptDisplay)
async def get_prompt(id: str, current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    # Note: Using 'id' in path to match your logic
    prompt = await prompt_service.get_prompt_by_id(id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return prompt

@router.put("/{id}", response_model=PromptDisplay)
async def update_prompt(
    id: str,
    prompt_update: PromptUpdate,
    current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    updated_prompt = await prompt_service.update_prompt_by_id(id, prompt_update)
    if not updated_prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return updated_prompt

@router.delete("/{id}")
async def delete_prompt(id: str, current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    deleted = await prompt_service.delete_prompt_by_id(id)
    # MongoDB delete_one returns an object with deleted_count
    if hasattr(deleted, "deleted_count") and deleted.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return {"message": "Prompt successfully deleted"}