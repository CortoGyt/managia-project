import os

from app.api.dependencies import (
    exiger_roles,
    obtenir_utilisateur_courant,
    valider_droits_modele,
    valider_modele_autorise,
    verifier_budget,
)
from app.connector.eden_client import EdenAIClient
from app.core.logger import get_logger
from app.core.rate_limit import RATE_LIMIT_DATA_OPS, cle_utilisateur_ou_ip
from app.factory.domain.factory.ai_model_factory import AIModelFactory

# Imports Factory
from app.factory.infrastructure.mongo_config_repository import (
    MongoModelConfigRepository,
)
from app.models.image_model import ImageRequest, ImageResponse
from app.services.image_service import ImageService
from fastapi import APIRouter, HTTPException, Request, Response, Security
from slowapi import Limiter

router = APIRouter()
limiter = Limiter(
    key_func=cle_utilisateur_ou_ip,
    enabled=os.getenv("DISABLE_RATE_LIMIT", "").strip().lower() not in ("1", "true", "yes"),
)
logger = get_logger(__name__)

# Initialisation des composants

eden_client = EdenAIClient()
image_service = ImageService(eden_client)

# Initialisation Factory
config_repo = MongoModelConfigRepository()
factory = AIModelFactory(config_repo)

@router.post("/generate-image/", response_model=ImageResponse)
@limiter.limit(RATE_LIMIT_DATA_OPS)
async def generer_image_endpoint(
    request: Request,
    response: Response,
    body: ImageRequest,
    current_user = Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé")),
    _ = Security(verifier_budget)
):
    """
    Génère une nouvelle image via une IA spécifiée et enregistre le résultat.

    Cette route utilise une Factory pour instancier dynamiquement le modèle
    correspondant au 'model_id' fourni, puis délègue la génération à EdenAI
    tout en sauvegardant les métadonnées en base.

    Args:
        request (ImageRequest): Objet contenant le prompt et l'identifiant du modèle d'IA.
        current_user (User): L'utilisateur authentifié récupéré via le jeton de sécurité.

    Raises:
        HTTPException: Si le modèle spécifié est introuvable ou si l'appel à l'API de génération échoue.
        HTTPException: En cas d'erreur de communication avec la base de données.

    Returns:
        ImageResponse: Un objet contenant l'URL de l'image, les métadonnées et l'identifiant unique.
    """
    # Vérifie que le modèle est autorisé pour cet organisme (niveau organisme)
    valider_modele_autorise(request, body.model_id)

    # Vérifie les droits de session de l'utilisateur (niveau utilisateur/session) contournement Admin/SuperAdmin
    await valider_droits_modele(current_user, body.model_id)

    # 1. La Factory crée l'instance du modèle
    model_instance = await factory.create(body.model_id)
    # 2. Service gère la génération et la persistance
    result = await image_service.creer_image(
        model_instance=model_instance,
        prompt=body.prompt,
        user_email=current_user.email,
        organism_id=current_user.organism_id
    )
    # 3. Mapping de l'identifiant pour la réponse
    result["id"] = str(result["_id"])
    return result

@router.get("/user-images/", response_model=list[ImageResponse])
async def obtenir_images_utilisateur(current_user = Security(obtenir_utilisateur_courant)):
    """
    Récupère l'historique complet des images générées par l'utilisateur connecté.

    Args:
        current_user (User): L'utilisateur authentifié (injecté par Security).

    Raises:
        HTTPException: Si une erreur survient lors de la récupération des documents MongoDB.

    Returns:
        List[ImageResponse]: Une liste d'objets représentant chaque image (URL, date, paramètres).
    """
    images = await image_service.obtenir_images_par_utilisateur(current_user.email)
    cleaned_images = []
    for img in images:
        # Transformation cruciale : Mongo _id -> string id
        if "_id" in img:
            img["_id"] = str(img["_id"])
        cleaned_images.append(img)
    return cleaned_images

@router.delete("/delete-image/{image_id}")
async def supprimer_image(image_id: str, current_user = Security(obtenir_utilisateur_courant)):
    """
    Supprime une image spécifique de la base de données.

    Args:
        image_id (str): L'identifiant MongoDB de l'image à supprimer.
        current_user (User): L'utilisateur authentifié demandant la suppression.

    Raises:
        HTTPException: Si l'image n'est pas trouvée (404).
        HTTPException: Si une erreur survient lors de la suppression en base de données.

    Returns:
        dict: Un message confirmant le succès de l'opération ou le nombre de documents supprimés.
    """
    result = await image_service.supprimer_image_par_id(image_id, current_user)
    if result.get("message") == "Image non trouvée":
        raise HTTPException(status_code=404, detail="Image non trouvée")
    return result
