from typing import List, Optional
import base64

from fastapi import APIRouter, HTTPException, status, Security, UploadFile, Form, Query
from datetime import datetime

from app.api.dependencies import get_current_user, check_user_role
from app.crud.prompt_crud import PromptCRUD
from app.models.prompt_model import PromptDisplay, PromptUpdate
from app.connector.eden_client import EdenAIClient

router = APIRouter()
eden_client = EdenAIClient()


class PromptServices:
    """
    Services pour gérer les prompts via EdenAI.
    """

    def __init__(self):
        self.prompt_crud = PromptCRUD()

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

        # Appel à EdenAI
        eden_response = await eden_client.call_text_generation(
            prompt=user_prompt,
            max_tokens=100,
            providers=[model_id]
        )
        generated_result = eden_response.get("generated_text", "")
        cost = eden_response.get("cost", 0)

        # Sauvegarde dans MongoDB
        return self.prompt_crud.create_prompt_from_external(
            prompt_data=prompt_data,
            generated_response=generated_result,
            user_email=current_user.email,
            page=page,
            modelused=model_id,
            cost=cost
        )


prompt_services = PromptServices()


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
