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
    """
    Crée un prompt textuel, génère une réponse via l'IA et enregistre l'échange.

    Cette route utilise la Factory pour obtenir l'instance technique du modèle 
    correspondant à model_id. Le CRUD se charge ensuite de l'appel à EdenAI, 
    de la gestion optionnelle des fichiers joints et du stockage en base de données.

    Args:
        model_id (str): L'identifiant du modèle d'IA à utiliser.
        page (str): Identifiant de la page ou du contexte d'origine du chat.
        user_prompt (str): Le contenu textuel de la question utilisateur.
        file (Optional[UploadFile]): Fichier optionnel joint au prompt.
        current_user (User): L'utilisateur authentifié.

    Raises:
        HTTPException: Si le rôle utilisateur est insuffisant.
        HTTPException: En cas d'erreur lors de l'instanciation du modèle ou de la génération IA (500).

    Returns:
        PromptDisplay: L'objet complet incluant la question, la réponse générée et les métadonnées.
    """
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
        
        return new_prompt

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/list_prompt_user", response_model=List[PromptDisplay])
async def list_prompts_user(current_user = Security(get_current_user)):
    """
    Récupère la liste complète des prompts associés à l'utilisateur connecté.

    Args:
        current_user (User): L'utilisateur authentifié.

    Returns:
        List[PromptDisplay]: Historique global des échanges de l'utilisateur.
    """
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompts = prompt_crud.get_prompts_by_user(current_user.email)
    
    # Tri spécifique pour le format MongoDB {"$date": "..."}
    prompts.sort(key=lambda x: x.get("created_at", {}).get("$date", "") if isinstance(x.get("created_at"), dict) else str(x.get("created_at", "")))
    return prompts

@router.get("/prompts/{prompt_id}", response_model=PromptDisplay)
async def get_prompt(prompt_id: str, current_user = Security(get_current_user)):
    """
    Récupère un prompt spécifique par son identifiant unique.

    Args:
        prompt_id (str): Identifiant MongoDB du prompt.
        current_user (User): L'utilisateur authentifié.

    Raises:
        HTTPException: Si le prompt n'existe pas dans la base de données (404).

    Returns:
        PromptDisplay: Les détails du prompt demandé.
    """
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
    """
    Met à jour les informations d'un prompt existant (ex: notation, feedback).

    Args:
        prompt_id (str): Identifiant du prompt à modifier.
        prompt_update (PromptUpdate): Données de mise à jour.
        current_user (User): L'utilisateur authentifié.

    Raises:
        HTTPException: Si le prompt n'est pas trouvé (404).

    Returns:
        PromptDisplay: Le prompt mis à jour.
    """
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
    """
    Récupère l'historique des échanges filtré par modèle et par contexte de page.

    Args:
        model_id (str): Filtrer par le modèle utilisé.
        page (str): Filtrer par l'identifiant de la page.
        current_user (User): L'utilisateur authentifié.

    Returns:
        List[PromptDisplay]: Liste des échanges filtrés (Ancien -> Récent).
    """
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    
    prompts = prompt_crud.get_prompts_by_user_model_page(
        current_user.email, model_id, page
    )
    
    # Tri robuste pour le format MongoDB {"$date": "..."}
    prompts.sort(key=lambda x: x.get("created_at", {}).get("$date", "") if isinstance(x.get("created_at"), dict) else str(x.get("created_at", "")))
    return prompts

@router.get("/list_prompt_model", response_model=List[PromptDisplay])
async def list_prompts_by_model(
    model_id: str = Query(...),
    current_user = Security(get_current_user)
):
    """
    Récupère l'historique des échanges filtré exclusivement par modèle d'IA.

    Args:
        model_id (str): Identifiant du modèle utilisé.
        current_user (User): L'utilisateur authentifié.

    Returns:
        List[PromptDisplay]: Liste des échanges associés à ce modèle (Ancien -> Récent).
    """
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    
    prompts = prompt_crud.get_prompts_by_user_model(
        current_user.email, model_id
    )
    
    # Tri robuste
    prompts.sort(key=lambda x: x.get("created_at", {}).get("$date", "") if isinstance(x.get("created_at"), dict) else str(x.get("created_at", "")))
    return prompts