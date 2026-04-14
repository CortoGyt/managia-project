from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Security
from pydantic import BaseModel, ConfigDict
from datetime import datetime

# Imports de ton projet
from app.api.dependencies import get_current_user, check_user_role
from app.crud.model_crud import ModelCRUD
from app.core.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# --- Schémas Pydantic ---
class ModelConfigCreate(BaseModel):
    """
    Schéma de création pour la configuration d'un modèle d'IA.

    Attributes:
        name (str): Nom d'affichage du modèle (ex: "Mistral Small").
        provider (str): Identifiant du fournisseur technique (ex: "mistral").
        model_id (str): Identifiant unique utilisé par le front-end.
        model_path (str): Chemin ou nom technique exact chez le fournisseur (ex: "google/gemini-1.5-flash").
        endpoint (str): URL de l'API cible pour les requêtes de génération.
        type (str): Catégorie du modèle ("text", "image", "video").
        is_active (bool): État d'activation du modèle (True par défaut).
        options (dict): Paramètres additionnels optionnels (température, top_p, etc.).
    """
    model_config = ConfigDict(protected_namespaces=())
    name: str
    provider: str
    model_id: str
    model_path: str
    endpoint: str
    type: str
    is_active: bool = True
    options: Optional[dict] = {}

class ModelServices:
    """
    Services pour gérer la configuration des modèles IA en base de données.
    """
    def __init__(self):
        """
        Initialise le service avec une instance de ModelCRUD pour l'accès aux données.
        """
        self.model_crud = ModelCRUD()

    def transform_model(self, model: dict) -> dict:
        """
        Transforme un document brut MongoDB en format compatible avec FastAPI.

        Args:
            model (dict): Le document dictionnaire provenant de MongoDB.

        Returns:
            dict: Le dictionnaire transformé avec les champs 'id' et 'name'.
        """
        model_copy = model.copy()
        # Convert _id to id
        model_copy["id"] = str(model_copy.pop("_id"))
        # Map display_name to name for frontend compatibility
        if "display_name" in model_copy:
            model_copy["name"] = model_copy.pop("display_name")
        return model_copy

# Instance globale des services
model_services = ModelServices()

# --- Endpoints ---

@router.post("/", status_code=status.HTTP_201_CREATED)
async def add_new_model(
    config: ModelConfigCreate, 
    current_user=Security(get_current_user)
):
    """
    Ajoute une nouvelle configuration de modèle d'IA dans le catalogue.

    L'accès est strictement réservé aux utilisateurs ayant le rôle "SuperAdmin".

    Args:
        config (ModelConfigCreate): Les paramètres de configuration du nouveau modèle.
        current_user (User): L'utilisateur authentifié (SuperAdmin requis).

    Raises:
        HTTPException: Si l'utilisateur n'a pas les droits requis.
        HTTPException: En cas d'échec de l'insertion en base de données.

    Returns:
        dict: Un message de succès et l'identifiant unique du modèle créé.
    """
    check_user_role(current_user, ["SuperAdmin"])
    # AJOUT DU await ICI
    inserted_id = await model_services.model_crud.create_model_config(config.model_dump())
    return {"message": "Modèle configuré avec succès", "id": inserted_id}

@router.get("/")
async def get_all_models(current_user=Security(get_current_user)):
    """
    Récupère la liste exhaustive de tous les modèles configurés (actifs et inactifs).

    Accessible par les administrateurs et les formateurs internes pour la gestion du catalogue.

    Args:
        current_user (User): L'utilisateur authentifié (SuperAdmin or Admin).

    Raises:
        HTTPException: Si l'utilisateur n'a pas les droits de lecture.

    Returns:
        list[dict]: La liste des configurations de modèles transformées.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin"])
    # AJOUT DU await ICI
    models = await model_services.model_crud.list_models()
    return [model_services.transform_model(m) for m in models]

@router.get("/active")
async def get_all_active_models():
    """
    Récupère tous les modèles actuellement activés (public).

    Cette route permet au front-end de récupérer tous les modèles disponibles
    pour déterminer le type d'un modèle sélectionné.

    Returns:
        list[dict]: La liste de tous les modèles actifs.
    """
    try:
        models = model_services.model_crud.list_models()
        active_models = [m for m in models if m.get("is_active", False)]
        return [model_services.transform_model(m) for m in active_models]
    except Exception as e:
        logger.error(f"Error fetching active models: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching models")

@router.get("/active/{model_type}")
async def get_active_models(model_type: str):
    """
    Récupère les modèles actuellement activés pour un type spécifique (public).

    Cette route permet au front-end de lister les modèles disponibles pour 
    l'utilisateur final (ex: liste des modèles de texte).

    Args:
        model_type (str): Le type de modèle recherché ("text", "image" ou "video").

    Raises:
        HTTPException: En cas d'erreur interne du serveur ou si le type est invalide.

    Returns:
        list[dict]: La liste des modèles actifs correspondant au type.
    """
    try:
        # CRUD
        models = model_services.model_crud.get_active_models_by_type(model_type)
        return [model_services.transform_model(m) for m in models]
    except Exception as e:
        logger.error(f"Error fetching active models by type: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching models")