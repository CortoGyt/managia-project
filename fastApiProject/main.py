# S'assure que python-multipart est chargé EN PREMIER, avant toute initialisation FastAPI/Starlette
# Cela évite les avertissements de dépréciation concernant multipart manquant

import asyncio
import os
import uuid
from contextlib import asynccontextmanager

import uvicorn
from app.api.endpoints import (
    admin,
    comments,
    csv_import,
    documentation,
    factures,
    finalize_auth,
    groups,
    image,
    login,
    mails,
    models,
    organismes,
    pdf_maker,
    preferences,
    prompts,
    reglages,
    session_templates,
    sessions,
    stats,
    usage,
    users,
    users_management,
    video,
)
from app.api.endpoints.video import video_service
from app.api.middleware import PreferenceMiddleware
from app.connector.connectorBDD import MongoAccess
from app.core.error_handler import app_exception_handler, validation_exception_handler
from app.core.exceptions import AppException
from app.core.logger import get_logger, request_id_var
from app.crud.model_crud import ModelCRUD
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

# Initialisation du logger
logger = get_logger(__name__)

# --- Configuration du limiteur de débit ---
limiter = Limiter(key_func=get_remote_address)

# Chargement des variables d'environnement
load_dotenv()

# Initialisation de l'application FastAPI
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Exécute les tâches de démarrage via l'API lifespan de FastAPI."""
    app.state.model_crud = ModelCRUD()
    logger.info("✓ Singleton ModelCRUD initialisé au démarrage")

    # Garantit les index critiques (idempotent, ne bloque pas le démarrage en cas d'échec)
    if os.getenv("APP_ENV") != "test":
        try:
            from scripts.init_matricule_infrastructure import create_indexes
            create_indexes()
            logger.info("✓ Index de l'infrastructure matricule vérifiés/créés")
        except Exception as e:  # noqa: BLE001
            logger.error(f" Échec de l'initialisation des index matricule au démarrage : {e}")

        try:
            from scripts.init_preferences_index import main as init_preferences_indexes
            init_preferences_indexes()
            logger.info("✓ Index des préférences vérifié/créé")
        except Exception as e:  # noqa: BLE001
            logger.error(f" Échec de l'initialisation de l'index des préférences au démarrage : {e}")
    else:
        logger.info(" Initialisation des index ignorée (APP_ENV=test)")

    tache_rattrapage = None
    if os.getenv("APP_ENV") != "test":
        tache_rattrapage = asyncio.create_task(video_service.boucle_rattrapage())
        logger.info("✓ Tâche de rattrapage des réservations vidéo démarrée")

    yield

    if tache_rattrapage is not None:
        tache_rattrapage.cancel()


app = FastAPI(
    title="Manag'IA API",
    version="1.0.0",
    description="API pour AI Education Suite",
    root_path="/api",
    openapi_url="/openapi.json",
    docs_url="/docs",
    lifespan=lifespan,
)

# Attache le limiteur de débit à l'application
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, lambda request, exc: JSONResponse(
    status_code=429,
    content={"detail": f"Limite de débit dépassée : {exc.detail}"}
))

# --- Gestionnaires d'exceptions globaux pour une gestion d'erreurs cohérente ---
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# --- Middleware d'identifiant de requête ---
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    token = request_id_var.set(req_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    request_id_var.reset(token)
    return response

# Initialisation de MongoDB
mongo_access = MongoAccess()
mongo_access.initialize_db()

# --- Configuration CORS (support des cookies HttpOnly) ---
# ✓ allow_credentials=True est REQUIS pour que les cookies HttpOnly fonctionnent entre origines
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
allowed_origins = [origin.strip() for origin in allowed_origins]

logger.info(f"Origines autorisées CORS : {allowed_origins}")
logger.info("✓ Support des cookies HttpOnly activé (allow_credentials=True)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["authorization", "content-type", "x-organism-id"],
    expose_headers=["X-Budget-Warning", "X-Budget-Remaining", "X-Request-ID"],
    max_age=3600,
)

# --- Middleware de préférences (validation de l'organisme + chargement du modèle) ---
app.add_middleware(PreferenceMiddleware)

# --- Enregistrement des routeurs ---
app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(users_management.router, prefix="/users", tags=["users"])
app.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
app.include_router(session_templates.router, prefix="/session-templates", tags=["session-templates"])
app.include_router(groups.router, prefix="/groups", tags=["groups"])
app.include_router(prompts.router, prefix="/prompts", tags=["prompts"])
app.include_router(login.router, prefix="/auth", tags=["auth"])
app.include_router(finalize_auth.router, prefix="/auth", tags=["auth"])
app.include_router(documentation.router, prefix="/documentation", tags=["documentation"])
app.include_router(comments.router, prefix="/comments", tags=["comments"])
app.include_router(pdf_maker.router, prefix="/pdf", tags=["pdf"])
app.include_router(mails.router, prefix="/mail", tags=["mail"])
app.include_router(image.router, prefix="/images", tags=["images"])
app.include_router(video.router, prefix="/videos", tags=["videos"])
app.include_router(factures.router, prefix="/factures", tags=["factures"])
app.include_router(organismes.router, prefix="/organismes", tags=["organismes"])
app.include_router(preferences.router, prefix="/organismes", tags=["preferences"])
app.include_router(models.router, prefix="/models", tags=["models"])
app.include_router(usage.router, prefix="/usage", tags=["usage"])
app.include_router(csv_import.router, prefix="/users/import", tags=["import"])
app.include_router(stats.router, prefix="/stats", tags=["stats"])
app.include_router(admin.router, tags=["admin"])
app.include_router(reglages.router, prefix="/reglages", tags=["reglages"])

@app.get("/")
async def root():
    """Endpoint de vérification de santé."""
    return {"message": "Bienvenue sur le service API Manag'IA", "status": "operational"}

@app.get("/health")
async def health():
    """Vérification de santé détaillée."""
    try:
        # Tente de pinguer MongoDB
        mongo_access.client.admin.command('ping')
        return {
            "status": "healthy",
            "services": {
                "mongodb": "connected"
            }
        }
    except Exception as e:  # noqa: BLE001
        logger.error(f"Échec de la vérification de santé : {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }

@app.post("/init/superadmin")
async def init_superadmin():
    """
    Initialise l'utilisateur superadmin (idempotent - crée uniquement s'il n'existe pas).
    À appeler une seule fois pour amorcer la base de données avec les identifiants superadmin.
    Utilise SUPERADMIN_EMAIL et SUPERADMIN_PASSWORD définis dans l'environnement.

    Returns:
        dict : statut de la création du superadmin
    """
    try:
        mongo_access.create_superadmin()
        return {
            "status": "success",
            "message": "Superadmin initialisé avec succès",
            "email": os.getenv("SUPERADMIN_EMAIL")
        }
    except Exception as e:  # noqa: BLE001
        logger.error(f"Échec de l'initialisation du superadmin : {e}")
        return {
            "status": "error",
            "message": str(e)
        }

# --- Génération du schéma OpenAPI ---
try:
    openapi_schema = get_openapi(
        title="Manag'IA API",
        version="1.0.0",
        description="API pour AI Education Suite",
        routes=app.routes,
    )
    app.openapi_schema = openapi_schema
    logger.info("Schéma OpenAPI généré avec succès")
except Exception as e:  # noqa: BLE001
    logger.error(f"Erreur lors de la génération du schéma OpenAPI : {e}")

if __name__ == "__main__":
    port = int(os.getenv("API_PORT", "8000"))
    logger.info(f"Démarrage du serveur FastAPI sur 0.0.0.0:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
