import os

from app.api.dependencies import (
    check_budget,
    get_current_user,
    require_roles,
    validate_model_allowed,
    validate_model_rights,
)
from app.connector.eden_client import EdenAIClient
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_DATA_OPS
from app.factory.domain.factory.ai_model_factory import AIModelFactory

# Imports Factory
from app.factory.infrastructure.mongo_config_repository import (
    MongoModelConfigRepository,
)
from app.models.video_model import VideoRequest, VideoResponse
from app.services.video_service import VideoService
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    HTTPException,
    Query,
    Request,
    Response,
    Security,
)
from slowapi import Limiter
from slowapi.util import get_remote_address

logger = get_logger(__name__)
router = APIRouter()
limiter = Limiter(
    key_func=get_remote_address,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
limiter = Limiter(key_func=get_remote_address)

# Initialisation des composants

edenai_client = EdenAIClient()
video_service = VideoService(edenai_client)

# Initialisation Factory
config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.get("/", response_model=list[VideoResponse])
async def get_videos(
    user_email: str | None = Query(None),
    sort: str | None = Query("created_at"),
    current_user = Security(get_current_user)
):
    """
    Récupère la liste des vidéos avec filtrage optionnel.

    Args:
        user_email (str, optional): Filtrer les vidéos par email utilisateur.
        sort (str, optional): Sens du tri, 'asc' ou 'desc' (par défaut : 'desc'). Trie toujours par created_at.
        current_user: L'utilisateur authentifié.

    Returns:
        List[VideoResponse]: Liste des vidéos correspondant aux critères.
    """
    # Interprète le paramètre sort : 'asc'/'desc' ou toute autre valeur revient à 'desc'
    # Le paramètre sort servait auparavant de nom de champ, il indique désormais la direction
    sort_field = "created_at"  # Trie toujours par created_at
    sort_direction = "desc"  # Décroissant par défaut (les plus récentes en premier)

    if sort and sort.lower() == "asc":
        sort_direction = "asc"

    videos = await video_service.get_all_videos(
        user_email=user_email,
        sort_by=sort_field,
        sort_direction=sort_direction,
        current_user=current_user
    )
    for v in videos:
        v["id"] = str(v.get("_id"))
    return videos

@router.post("/generate-video/", response_model=VideoResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def generate_video_endpoint(
    request: Request,
    response: Response,
    body: VideoRequest = Body(...),
    background_tasks: BackgroundTasks = None,
    current_user = Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé")),
    _ = Security(check_budget)
):
    """
    Lance la génération d'une vidéo de manière asynchrone.

    Cette route initialise une tâche de génération vidéo. Comme la création de vidéo
    est un processus long (souvent plusieurs minutes), elle utilise un système de
    tâches de fond (BackgroundTasks) pour effectuer le 'polling' (vérification d'état)
    pendant que l'utilisateur reçoit une réponse immédiate avec un statut 'PENDING'.



    Args:
        request (VideoRequest): Contient le prompt et l'ID du modèle de génération vidéo.
        background_tasks (BackgroundTasks): Gestionnaire FastAPI pour lancer la tâche de polling.
        current_user (User): L'utilisateur authentifié (SuperAdmin, Formateur ou Formé).

    Raises:
        HTTPException: Si le rôle utilisateur est insuffisant (403).
        HTTPException: En cas d'erreur lors de l'initialisation de la tâche ou de l'appel API (500).

    Returns:
        VideoResponse: Un objet incluant l'ID de la tâche et le statut initial 'PENDING'.
    """
    # Vérifie que le modèle est autorisé pour cet organisme (niveau organisme)
    validate_model_allowed(request, body.model_id)

    # Vérifie les droits de session de l'utilisateur (niveau utilisateur/session, contournement Admin/SuperAdmin)
    await validate_model_rights(current_user, body.model_id)

    # 1. Préparation du modèle via la Factory
    model_instance = await factory.create(body.model_id)

    # 2. Création de la vidéo en base (Statut PENDING)
    video_doc = await video_service.create_pending_video(
        model_instance=model_instance,
        prompt=body.prompt,
        user_email=current_user.email,
        organism_id=current_user.organism_id
    )
    if background_tasks:
        background_tasks.add_task(
            video_service.update_video_after_polling,
            video_doc["_id"],
            video_doc["public_id"],
            model_instance.provider,
            current_user.organism_id
        )

    # 4. Mapping pour le retour immédiat (Pydantic attend 'id')
    video_doc["id"] = str(video_doc["_id"])
    return video_doc

@router.get("/user-videos/", response_model=list[VideoResponse])
async def get_user_videos(current_user = Security(get_current_user)):
    """
    Récupère l'historique des vidéos générées par l'utilisateur connecté.

    Args:
        current_user (User): L'utilisateur authentifié.

    Returns:
        List[VideoResponse]: Liste des documents vidéo incluant les URLs et les statuts (PENDING, SUCCEEDED, FAILED).
    """
    videos = await video_service.get_videos_by_user(current_user.email)
    for v in videos:
        v["id"] = v.get("_id")
    return videos

@router.delete("/delete-video/{video_id}")
async def delete_video(video_id: str, current_user = Security(get_current_user)):
    """
    Supprime une vidéo de la base de données.

    Args:
        video_id (str): L'identifiant unique de la vidéo à supprimer.
        current_user (User): L'utilisateur authentifié.

    Raises:
        HTTPException: Si la vidéo n'est pas trouvée (404).

    Returns:
        dict: Confirmation du succès de la suppression.
    """
    result = await video_service.delete_video_by_id(video_id, current_user)
    if result.get("message") == "Vidéo introuvable":
        raise HTTPException(status_code=404, detail="Vidéo non trouvée")
    return result
