from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Security
from pydantic import BaseModel, ConfigDict
from datetime import datetime

# Imports de ton projet
from app.api.dependencies import get_current_user, check_user_role
from app.crud.model_crud import ModelCRUD

router = APIRouter()

# --- Schémas Pydantic ---
class ModelConfigCreate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    name: str          # Nom affiché (ex: "Mistral Small")
    provider: str      # Clé technique (ex: "mistral")
    model_id: str      # ID envoyé par le front (ex: "google")
    model_path: str    # ID technique EdenAI (ex: "google/gemini-1.5-flash")
    endpoint: str      # L'URL EdenAI (ex: "https://api.edenai.run/v2/text/generation")
    type: str          # "text", "image", "video"
    is_active: bool = True
    options: Optional[dict] = {}

class ModelServices:
    """
    Services pour gérer la configuration des modèles IA en base de données.
    """
    def __init__(self):
        self.model_crud = ModelCRUD()

    def transform_model(self, model: dict) -> dict:
        """Transforme l'objet MongoDB pour FastAPI."""
        model_copy = model.copy()
        model_copy["id"] = str(model_copy.pop("_id"))
        return model_copy

# Instance globale des services
model_services = ModelServices()

# --- Endpoints ---

@router.post("/", status_code=status.HTTP_201_CREATED)
async def add_new_model(
    config: ModelConfigCreate, 
    current_user=Security(get_current_user)
):
    check_user_role(current_user, ["SuperAdmin"])
    # AJOUT DU await ICI
    inserted_id = await model_services.model_crud.create_model_config(config.dict())
    return {"message": "Modèle configuré avec succès", "id": inserted_id}

@router.get("/")
async def get_all_models(current_user=Security(get_current_user)):
    check_user_role(current_user, ["SuperAdmin", "Formateur-int"])
    # AJOUT DU await ICI
    models = await model_services.model_crud.list_models()
    return [model_services.transform_model(m) for m in models]

@router.get("/active/{model_type}")
async def get_active_models(model_type: str):
    try:
        #CRUD
        models = model_services.model_crud.get_active_models_by_type(model_type)
        print(f"DEBUG API MODELS: {models[0]}")
        return [model_services.transform_model(m) for m in models]
    except Exception as e:
        print(f"Erreur Backend: {e}")
        raise HTTPException(status_code=500, detail=str(e))