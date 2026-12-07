import os

from app.api.dependencies import (
    exiger_roles,
    valider_droits_modele,
    valider_modele_autorise,
    verifier_budget,
)
from app.connector.eden_client import EdenAIClient
from app.core.config import settings
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_DATA_OPS, cle_utilisateur_ou_ip
from app.factory.domain.factory.ai_model_factory import AIModelFactory
from app.factory.infrastructure.mongo_config_repository import (
    MongoModelConfigRepository,
)
from app.models.prompt_model import ComparisonDisplay, PromptDisplay, PromptUpdate
from app.services.prompt_service import PromptService
from fastapi import (
    APIRouter,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    Security,
    status,
)
from slowapi import Limiter

router = APIRouter()
limiter = Limiter(
    key_func=cle_utilisateur_ou_ip,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
logger = get_logger(__name__)

# Constante des rôles
ALLOWED_ROLES = ["SuperAdmin", "Admin", "Formateur", "Formé"]

# --- Initialisation ---
api_key = settings.EDEN_API_KEY

if not api_key:
    logger.error("CRITIQUE : EDEN_API_KEY introuvable dans les variables d'environnement.")

eden_client = EdenAIClient(api_key=api_key)
prompt_service = PromptService(eden_client)
factory = AIModelFactory(MongoModelConfigRepository())

# --- 1. ROUTES DE RECHERCHE ET DE LISTAGE ---

@router.get("/list_prompts_page", response_model=list[PromptDisplay])
async def lister_prompts_page(
    model_id: str = Query(...),
    page: str = Query(...),
    current_user = Security(exiger_roles(*ALLOWED_ROLES))
):
    prompts = await prompt_service.lister_prompts_par_modele_et_page(
        current_user.email, model_id, page
    )
    return prompts if prompts is not None else []

@router.get("/list_prompt_user", response_model=list[PromptDisplay])
async def lister_prompts_utilisateur(current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    return await prompt_service.lister_prompts_utilisateur(current_user.email)

# --- 2. ROUTES DE CRÉATION ET D'ACTION ---

@router.post("/compare", response_model=ComparisonDisplay, status_code=201)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def creer_comparaison(
    request: Request,
    response: Response,
    model_id_1: str = Query(...),
    model_id_2: str = Query(...),
    page: str = Query(...),
    user_prompt: str = Form(...),
    current_user = Security(exiger_roles(*ALLOWED_ROLES)),
    _ = Security(verifier_budget)
):
    if model_id_1 == model_id_2:
        raise HTTPException(status_code=400, detail="Choisissez deux modèles différents pour comparer")

    # Vérifie que le modèle est autorisé (niveau organisme)
    valider_modele_autorise(request, model_id_1)
    valider_modele_autorise(request, model_id_2)

    # Vérifie les droits de session de l'utilisateur (niveau utilisateur/session, contournement Admin/SuperAdmin)
    await valider_droits_modele(current_user, model_id_1)
    await valider_droits_modele(current_user, model_id_2)

    # Attente de la factory (asynchrone)
    model_instance_1 = await factory.create(model_id_1)
    model_instance_2 = await factory.create(model_id_2)

    # Attente du service (asynchrone)
    comparison = await prompt_service.creer_comparaison(
        model_instance_1=model_instance_1,
        model_instance_2=model_instance_2,
        user_prompt=user_prompt,
        user_email=current_user.email,
        page=page,
        organism_id=current_user.organism_id
    )
    return comparison

@router.post("/create_prompt/{model_id}", response_model=PromptDisplay, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def creer_prompt_endpoint(
    request: Request,
    response: Response,
    model_id: str,
    page: str = Query(...),
    user_prompt: str = Form(...),
    current_user = Security(exiger_roles(*ALLOWED_ROLES)),
    _ = Security(verifier_budget)
):
    # Vérifie que le modèle est autorisé (niveau organisme)
    valider_modele_autorise(request, model_id)

    # Vérifie les droits de session de l'utilisateur (niveau utilisateur/session, contournement Admin/SuperAdmin)
    await valider_droits_modele(current_user, model_id)

    # Attente de la factory (asynchrone)
    model_instance = await factory.create(model_id)

    # Attente du service (asynchrone)
    new_prompt = await prompt_service.creer_prompt(
        model_instance=model_instance,
        user_prompt=user_prompt,
        user_email=current_user.email,
        page=page,
        organism_id=current_user.organism_id
    )
    return new_prompt

# --- 3. ROUTES PAR ID DYNAMIQUE ---

@router.get("/get/{id}", response_model=PromptDisplay)
async def obtenir_prompt(id: str, current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    prompt = await prompt_service.obtenir_prompt_par_id(id, current_user)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return prompt

@router.put("/update/{id}", response_model=PromptDisplay)
async def mettre_a_jour_prompt(id: str, prompt_update: PromptUpdate, current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    updated = await prompt_service.mettre_a_jour_prompt_par_id(id, prompt_update, current_user)
    if not updated:
        raise HTTPException(status_code=404, detail="Prompt non trouvé")
    return updated

@router.delete("/delete/{id}")
async def supprimer_prompt(id: str, current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    await prompt_service.supprimer_prompt_par_id(id, current_user)
    return {"message": "Supprimé"}

# --- 4. LISTAGES DE COMPARAISONS ---

@router.get("/list_comparisons_user", response_model=list[ComparisonDisplay])
async def lister_comparaisons_utilisateur(current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    return await prompt_service.lister_comparaisons_utilisateur(current_user.email)

@router.get("/list_comparisons_page", response_model=list[ComparisonDisplay])
async def lister_comparaisons_page(page: str = Query(...), current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    return await prompt_service.lister_comparaisons_par_page(current_user.email, page)

@router.get("/comparisons/{id}", response_model=ComparisonDisplay)
async def obtenir_comparaison(id: str, current_user = Security(exiger_roles(*ALLOWED_ROLES))):
    comparison = await prompt_service.obtenir_comparaison_par_id(id, current_user)
    if not comparison:
        raise HTTPException(status_code=404, detail="Comparaison introuvable")
    return comparison
