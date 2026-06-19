from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Security, UploadFile, Form, Query, Request
from fastApiProject.app.api.dependencies import require_roles, validate_model_allowed
from fastApiProject.app.core.exceptions import AppException
from fastApiProject.app.core.config import settings
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.services.prompt_service import PromptService
from fastApiProject.app.models.prompt_model import PromptDisplay, PromptUpdate, ComparisonDisplay
from fastApiProject.app.connector.eden_client import EdenAIClient
from fastApiProject.app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from fastApiProject.app.factory.domain.factory.ai_model_factory import AIModelFactory

router = APIRouter()
logger = get_logger(__name__)

# Roles constant
ALLOWED_ROLES = ["SuperAdmin", "Admin", "Formateur", "Formé"]

# --- Initialization ---
api_key = settings.EDEN_API_KEY

if not api_key:
    logger.error("CRITICAL: EDEN_API_KEY not found in environment variables!")

eden_client = EdenAIClient(api_key=api_key)
prompt_service = PromptService(eden_client)
factory = AIModelFactory(MongoModelConfigRepository())

# --- 1. SEARCH AND LISTING ROUTES ---

@router.get("/list_prompts_page", response_model=List[PromptDisplay])
async def list_prompts_page(
    model_id: str = Query(...),
    page: str = Query(...),
    current_user = Security(require_roles(*ALLOWED_ROLES))
):
    try:
        prompts = await prompt_service.list_prompts_by_model_and_page(
            current_user.email, model_id, page
        )
        return prompts if prompts is not None else []
    except Exception as e:
        logger.error(f"Error in list_prompts_page: {e}")
        raise AppException("Failed to list prompts", status_code=500, log_details=str(e))

@router.get("/list_prompt_user", response_model=List[PromptDisplay])
async def list_prompts_user(current_user = Security(require_roles(*ALLOWED_ROLES))):
    try:
        return await prompt_service.list_prompts_user(current_user.email)
    except Exception as e:
        logger.error(f"Error in list_prompts_user: {e}")
        raise AppException("Failed to list prompts", status_code=500, log_details=str(e))

# --- 2. CREATION AND ACTION ROUTES ---

@router.post("/compare", response_model=ComparisonDisplay, status_code=201)
async def create_comparison(
    request: Request,
    model_id_1: str = Query(...),
    model_id_2: str = Query(...),
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user = Security(require_roles(*ALLOWED_ROLES))
):
    try:
        # Validate both models are allowed
        validate_model_allowed(request, model_id_1)
        validate_model_allowed(request, model_id_2)

        # Awaiting factory (Async)
        model_instance_1 = await factory.create(model_id_1)
        model_instance_2 = await factory.create(model_id_2)

        # Awaiting Service (Async)
        comparison = await prompt_service.create_comparison(
            model_instance_1=model_instance_1,
            model_instance_2=model_instance_2,
            user_prompt=user_prompt,
            user_email=current_user.email,
            page=page,
            file=file
        )
        return comparison
    except HTTPException:
        # Re-raise HTTP exceptions (403, 404, etc.) as-is
        raise
    except Exception as e:
        logger.error(f"Error creating comparison: {e}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

@router.post("/create_prompt/{model_id}", response_model=PromptDisplay, status_code=status.HTTP_201_CREATED)
async def create_prompt_endpoint(
    request: Request,
    model_id: str,
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user = Security(require_roles(*ALLOWED_ROLES))
):
    try:
        # Validate model is allowed
        validate_model_allowed(request, model_id)

        # Awaiting factory (Async)
        model_instance = await factory.create(model_id)

        # Awaiting Service (Async)
        new_prompt = await prompt_service.create_prompt(
            model_instance=model_instance,
            user_prompt=user_prompt,
            user_email=current_user.email,
            page=page,
            file=file
        )
        return new_prompt
    except HTTPException:
        # Re-raise HTTP exceptions (403, 404, etc.) as-is
        raise
    except Exception as e:
        logger.error(f"Error creating prompt: {e}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

# --- 3. DYNAMIC ID ROUTES ---

@router.get("/get/{id}", response_model=PromptDisplay)
async def get_prompt(id: str, current_user = Security(require_roles(*ALLOWED_ROLES))):
    prompt = await prompt_service.get_prompt_by_id(id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return prompt

@router.put("/update/{id}", response_model=PromptDisplay)
async def update_prompt(id: str, prompt_update: PromptUpdate, current_user = Security(require_roles(*ALLOWED_ROLES))):
    updated = await prompt_service.update_prompt_by_id(id, prompt_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return updated

@router.delete("/delete/{id}")
async def delete_prompt(id: str, current_user = Security(require_roles(*ALLOWED_ROLES))):
    await prompt_service.delete_prompt_by_id(id)
    return {"message": "Deleted"}

# --- 4. COMPARISON LISTINGS ---

@router.get("/list_comparisons_user", response_model=List[ComparisonDisplay])
async def list_comparisons_user(current_user = Security(require_roles(*ALLOWED_ROLES))):
    return await prompt_service.list_comparisons_user(current_user.email)

@router.get("/list_comparisons_page", response_model=List[ComparisonDisplay])
async def list_comparisons_page(page: str = Query(...), current_user = Security(require_roles(*ALLOWED_ROLES))):
    return await prompt_service.list_comparisons_by_page(page)

@router.get("/comparisons/{id}", response_model=ComparisonDisplay)
async def get_comparison(id: str, current_user = Security(require_roles(*ALLOWED_ROLES))):
    comparison = await prompt_service.get_comparison_by_id(id)
    if not comparison:
        raise HTTPException(status_code=404, detail="Comparison non trouvée")
    return comparison
