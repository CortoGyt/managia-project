from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Security, UploadFile, Form, Query
from datetime import datetime, timezone

from app.api.dependencies import get_current_user, check_user_role
from app.crud.prompt_crud import PromptCRUD
from app.models.prompt_model import PromptDisplay, PromptUpdate
from app.connector.eden_client import EdenAIClient

# Factory
from app.factory.infrastructure.mongo_config_repository import MongoModelConfigRepository
from app.factory.domain.factory.ai_model_factory import AIModelFactory

router = APIRouter()

# Initialisation
eden_client = EdenAIClient()
prompt_crud = PromptCRUD(eden_client)
factory = AIModelFactory(MongoModelConfigRepository())

@router.post("/create_prompt/{model_id}", response_model=PromptDisplay, status_code=status.HTTP_201_CREATED)
async def create_prompt_endpoint(
    model_id: str,
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user = Security(get_current_user)
):
    """Crée un prompt textuel (LLM) via la Factory et le CRUD."""
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    
    try:
        # 1. Factory : On récupère l'instance du modèle (ex: "openai/gpt-4o")
        model_instance = await factory.create(model_id)

        # 2. CRUD : On gère l'appel EdenAI, le calcul des tokens et l'enregistrement
        new_prompt = await prompt_crud.create_prompt(
            model_instance=model_instance,
            user_prompt=user_prompt,
            user_email=current_user.email,
            page=page,
            file=file
        )
        
        # Mapping de l'ID pour Pydantic

        return new_prompt

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/list_prompt_user", response_model=List[PromptDisplay])
async def list_prompts_user(current_user = Security(get_current_user)):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompts = prompt_crud.get_prompts_by_user(current_user.email)
    return prompts

@router.get("/prompts/{prompt_id}", response_model=PromptDisplay)
async def get_prompt(prompt_id: str, current_user = Security(get_current_user)):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompt = prompt_crud.get_prompt_by_id(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return prompt

@router.put("/prompts/{prompt_id}", response_model=PromptDisplay)
async def update_prompt(
    prompt_id: str,
    prompt_update: PromptUpdate,
    current_user = Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    updated_prompt = prompt_crud.update_prompt_by_id(prompt_id, prompt_update)
    if not updated_prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return updated_prompt

@router.get("/list_prompts_page", response_model=List[PromptDisplay])
async def list_prompts_page(
    model_id: str = Query(...),
    page: str = Query(...),
    current_user = Security(get_current_user)
):
    """Récupère l'historique filtré par modèle et par page (utilisé par la fenêtre de chat)."""
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    
    # Appel de la méthode filtrée dans le CRUD
    prompts = prompt_crud.get_prompts_by_user_model_page(
        current_user.email, model_id, page
    )
    return prompts

@router.get("/list_prompt_model", response_model=List[PromptDisplay])
async def list_prompts_by_model(
    model_id: str = Query(...),
    current_user = Security(get_current_user)
):
    """Récupère l'historique filtré uniquement par modèle."""
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    
    prompts = prompt_crud.get_prompts_by_user_model(
        current_user.email, model_id
    )
    return prompts