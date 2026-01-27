from typing import List, Optional
import base64

from fastapi import APIRouter, HTTPException, status, Security, UploadFile, Form, Query
from datetime import datetime

from app.api.dependencies import get_current_user, check_user_role
from app.crud.prompt_crud import PromptCRUD
from app.crud.model_crud import ModelCRUD
from app.models.prompt_model import PromptDisplay, PromptUpdate
from app.connector.eden_client import EdenAIClient

from app.utilitaires.token_counter import TokenCounter

router = APIRouter()
eden_client = EdenAIClient()


class PromptServices:
    """
    Services pour gérer les prompts via EdenAI.
    """

    def __init__(self):
        self.prompt_crud = PromptCRUD()
        self.model_crud = ModelCRUD()

    async def files(self, file: UploadFile) -> dict:
        """Encode un fichier uploadé en base64."""
        if file:
            images_bytes = await file.read()
            image_base64 = base64.b64encode(images_bytes).decode("utf-8")
            return {"image": image_base64, "image_name": file.filename}
        return {"image": None, "image_name": None}

    def transform_prompt(self, prompt: dict) -> dict:
        """Transforme un document MongoDB en dictionnaire exploitable par FastAPI."""
        return {
            "user_email": prompt["user_email"],
            "user_prompt": prompt["user_prompt"],
            "generated_response": prompt["generated_response"],
            "prompt_id": str(prompt.get("_id")),
            "message": None,
            "modelused": prompt["modelused"],
            "page": prompt["page"],
            "image": prompt.get("image"),
            "image_name": prompt.get("image_name"),
            "created_at": prompt.get("created_at") or datetime.now().isoformat(),
            "tokens_in": prompt.get("tokens_in", 0),
            "tokens_out": prompt.get("tokens_out", 0),
            "total_tokens": prompt.get("total_tokens", 0),
            "cost": prompt.get("cost", 0),
            "created_at": prompt.get("created_at") or datetime.now().isoformat()
        }

    async def create_prompt(
        self,
        model_id: str,
        page: str = Query(...),
        user_prompt: str = Form(...),
        file: Optional[UploadFile] = None,
        current_user=Security(get_current_user)
    ) -> dict:
        """
        Crée un prompt en utilisant EdenAI.

        Args:
            model_id (str): Modèle EdenAI à utiliser.
            page (str): Page associée.
            user_prompt (str): Texte du prompt.
            file (UploadFile, optional): Fichier à envoyer.
            current_user: Utilisateur authentifié.

        Returns:
            dict: Prompt créé.
        """
        prompt_data = {"user_email": current_user.email, "user_prompt": user_prompt}
        file_data = await self.files(file)
        prompt_data.update(file_data)
        
        model_config = await self.model_crud.get_model_config(provider=model_id, model_type="text")
        
        if not model_config:
            raise HTTPException(status_code=404, detail=f"Modèle {model_id} non configuré en base.")

        precise_model_name = model_config["model_id"]

        # Calcul Input tokens
        input_tokens = TokenCounter.get_tokens(
            text=user_prompt, 
            provider=model_id, 
            model_id=precise_model_name
        )

        # Appeler EdenAI avec le nom précis trouvé en base
        eden_response = await eden_client.call_text_generation(
            prompt=user_prompt,
            provider=model_id,
            selected_model=precise_model_name,
            max_tokens=200,
        )
    
        generated_result = eden_response.get("generated_text", "")
        cost = eden_response.get("cost", 0)
        # On récupère le nom précis ici !
        precise_model = eden_response.get("model_used", model_id) 
        
        # Calcul Output tokens
        output_tokens = TokenCounter.get_tokens(
            text=generated_result, 
            provider=model_id, 
            model_id=precise_model_name
        )

        # Sauvegarde dans MongoDB avec le modèle précis
        return self.prompt_crud.create_prompt_from_external(
            prompt_data=prompt_data,
            generated_response=generated_result,
            user_email=current_user.email,
            page=page,
            modelused=precise_model, # On remplace model_id par precise_model
            cost=cost,
            tokens_in=input_tokens,  
            tokens_out=output_tokens,  
            total_tokens=input_tokens + output_tokens #
            )

prompt_services=PromptServices()
# -------------------- Endpoints --------------------

@router.post("/create_prompt/{model_id}", response_model=PromptDisplay, status_code=status.HTTP_201_CREATED)
async def create_prompt_endpoint(
    model_id: str,
    page: str = Query(...),
    user_prompt: str = Form(...),
    file: Optional[UploadFile] = None,
    current_user=Security(get_current_user)
):
    new_prompt = await prompt_services.create_prompt(
        model_id=model_id,
        page=page,
        user_prompt=user_prompt,
        file=file,
        current_user=current_user
    )
    return PromptDisplay(**new_prompt)


@router.get("/list_prompt_user", response_model=List[PromptDisplay])
async def list_prompts_user(current_user=Security(get_current_user)):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompts = prompt_services.prompt_crud.get_prompts_by_user(current_user.email)
    return [PromptDisplay(**prompt_services.transform_prompt(p)) for p in prompts]


@router.get("/list_prompts_page", response_model=List[PromptDisplay])
async def list_prompts_page(
    model_id: str,
    page: str,
    current_user=Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompts = prompt_services.prompt_crud.get_prompts_by_user_model_page(
        current_user.email, model_id, page
    )
    return [PromptDisplay(**prompt_services.transform_prompt(p)) for p in prompts]


@router.get("/list_prompt_model", response_model=List[PromptDisplay])
async def list_prompts_by_model(
    model_id: str,
    current_user=Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompts = prompt_services.prompt_crud.get_prompts_by_user_model(
        current_user.email, model_id
    )
    return [PromptDisplay(**prompt_services.transform_prompt(p)) for p in prompts]


@router.get("/prompts/{prompt_id}", response_model=PromptDisplay)
async def get_prompt(prompt_id: str, current_user=Security(get_current_user)):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompt = prompt_services.prompt_crud.get_prompt(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return PromptDisplay(**prompt_services.transform_prompt(prompt))


@router.put("/prompts/{prompt_id}", response_model=PromptDisplay)
async def update_prompt(
    prompt_id: str,
    prompt_update: PromptUpdate,
    current_user=Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int", "Formateur-ext", "Formé"])
    prompt_services.prompt_crud.update_prompt_by_id(prompt_id, prompt_update)
    updated_prompt = prompt_services.prompt_crud.get_prompt(prompt_id)
    return PromptDisplay(**prompt_services.transform_prompt(updated_prompt))
