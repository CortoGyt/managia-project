from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Security, UploadFile, Form, Query, Request, Response
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.rate_limit import RATE_LIMIT_DATA_OPS
from app.api.dependencies import require_roles, validate_model_allowed, validate_model_rights, check_budget
from app.core.exceptions import AppException
from app.core.config import settings
from app.core.logger import get_logger
from app.services.prompt_service import PromptService
from app.models.prompt_model import PromptDisplay, PromptUpdate, ComparisonDisplay
from app.connector.eden_client import EdenAIClient
from app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from app.factory.domain.factory.ai_model_factory import AIModelFactory

import os

router = APIRouter()
limiter = Limiter(
    key_func=get_remote_address,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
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
    prompts = await prompt_service.list_prompts_by_model_and_page(
        current_user.email, model_id, page
    )
    return prompts if prompts is not None else []

@router.get("/list_prompt_user", response_model=List[PromptDisplay])
async def list_prompts_user(current_user = Security(require_roles(*ALLOWED_ROLES))):
    return await prompt_service.list_prompts_user(current_user.email)

# --- 2. CREATION AND ACTION ROUTES ---

@router.post("/compare", response_model=ComparisonDisplay, status_code=201)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def create_comparison(
    request: Request,
    response: Response,
    model_id_1: str = Query(...),
    model_id_2: str = Query(...),
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user = Security(require_roles(*ALLOWED_ROLES)),
    _ = Security(check_budget)
):
    try:
        # Validate model is allowed (org-level)
        validate_model_allowed(request, model_id_1)
        validate_model_allowed(request, model_id_2)

        # Validate user session rights (user/session-level) — Admin/SuperAdmin bypass
        await validate_model_rights(current_user, model_id_1)
        await validate_model_rights(current_user, model_id_2)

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

@router.post("/create_prompt/{model_id}", response_model=PromptDisplay, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def create_prompt_endpoint(
    request: Request,
    response: Response,
    model_id: str,
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user = Security(require_roles(*ALLOWED_ROLES)),
    _ = Security(check_budget)
):
    try:
        # Validate model is allowed (org-level)
        validate_model_allowed(request, model_id)

        # Validate user session rights (user/session-level) — Admin/SuperAdmin bypass
        await validate_model_rights(current_user, model_id)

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

# --- 3. DYNAMIC ID ROUTES ---

@router.get("/get/{id}", response_model=PromptDisplay)
async def get_prompt(id: str, current_user = Security(require_roles(*ALLOWED_ROLES))):
    prompt = await prompt_service.get_prompt_by_id(id, current_user)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return prompt

@router.put("/update/{id}", response_model=PromptDisplay)
async def update_prompt(id: str, prompt_update: PromptUpdate, current_user = Security(require_roles(*ALLOWED_ROLES))):
    updated = await prompt_service.update_prompt_by_id(id, prompt_update, current_user)
    if not updated:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return updated

@router.delete("/delete/{id}")
async def delete_prompt(id: str, current_user = Security(require_roles(*ALLOWED_ROLES))):
    await prompt_service.delete_prompt_by_id(id, current_user)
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
    comparison = await prompt_service.get_comparison_by_id(id, current_user)
    if not comparison:
        raise HTTPException(status_code=404, detail="Comparison non trouvée")
    return comparison
