# Ensure python-multipart is loaded FIRST before any FastAPI/Starlette initialization
# This prevents deprecation warnings about missing multipart

import os
import uuid
from contextlib import asynccontextmanager

from app.api.endpoints import (
    admin,
    comments,
    csv_import,
    documentation,
    facture_pdf_maker,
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
    session_templates,
    sessions,
    stats,
    usage,
    users,
    users_management,
    video,
)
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

# Initialize logger
logger = get_logger(__name__)

# --- Rate Limiter Setup ---
limiter = Limiter(key_func=get_remote_address)

# Load environment variables
load_dotenv()

# Initialize FastAPI app
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup tasks using FastAPI lifespan API."""
    app.state.model_crud = ModelCRUD()
    logger.info("✓ ModelCRUD singleton initialized at startup")

    # Garantit les index critiques (idempotent, ne bloque pas le démarrage en cas d'échec)
    if os.getenv("APP_ENV") != "test":
        try:
            from scripts.init_matricule_infrastructure import create_indexes
            create_indexes()
            logger.info("✓ Matricule infrastructure indexes verified/created")
        except Exception as e:  # noqa: BLE001
            logger.error(f" Failed to initialize matricule indexes at startup: {e}")

        try:
            from scripts.init_preferences_index import main as init_preferences_indexes
            init_preferences_indexes()
            logger.info("✓ Preferences index verified/created")
        except Exception as e:  # noqa: BLE001
            logger.error(f" Failed to initialize preferences index at startup: {e}")
    else:
        logger.info(" Skipping index initialization (APP_ENV=test)")

    yield


app = FastAPI(
    title="Manag'IA API",
    version="1.0.0",
    description="API for AI Education Suite",
    root_path="/api",
    openapi_url="/openapi.json",
    docs_url="/docs",
    lifespan=lifespan,
)

# Attach rate limiter to app
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, lambda request, exc: JSONResponse(
    status_code=429,
    content={"detail": f"Rate limit exceeded: {exc.detail}"}
))

# --- Global exception handlers for consistent error handling ---
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# --- Request ID Middleware ---
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    token = request_id_var.set(req_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    request_id_var.reset(token)
    return response

# Initialize MongoDB
mongo_access = MongoAccess()
mongo_access.initialize_db()

# --- CORS Configuration (supports HttpOnly cookies) ---
# ✓ allow_credentials=True is REQUIRED for HttpOnly cookies to work across origins
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
allowed_origins = [origin.strip() for origin in allowed_origins]

logger.info(f"CORS allowed origins: {allowed_origins}")
logger.info("✓ HttpOnly cookie support enabled (allow_credentials=True)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["authorization", "content-type", "x-organism-id"],
    expose_headers=["X-Budget-Warning", "X-Budget-Remaining", "X-Request-ID"],
    max_age=3600,
)

# --- Preference Middleware (org validation + model loading) ---
app.add_middleware(PreferenceMiddleware)

# --- Register routers ---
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
app.include_router(facture_pdf_maker.router, prefix="/invoices", tags=["invoices"])
app.include_router(organismes.router, prefix="/organismes", tags=["organismes"])
app.include_router(preferences.router, prefix="/organismes", tags=["preferences"])
app.include_router(models.router, prefix="/models", tags=["models"])
app.include_router(usage.router, prefix="/usage", tags=["usage"])
app.include_router(csv_import.router, prefix="/users/import", tags=["import"])
app.include_router(stats.router, prefix="/stats", tags=["stats"])
app.include_router(admin.router, tags=["admin"])

@app.get("/")
async def root():
    """Health check endpoint."""
    return {"message": "Welcome to Manag'IA API service", "status": "operational"}

@app.get("/health")
async def health():
    """Detailed health check."""
    try:
        # Try to ping MongoDB
        mongo_access.client.admin.command('ping')
        return {
            "status": "healthy",
            "services": {
                "mongodb": "connected"
            }
        }
    except Exception as e:  # noqa: BLE001
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }

@app.post("/init/superadmin")
async def init_superadmin():
    """
    Initialize superadmin user (idempotent - only creates if not exists).
    Call this once to bootstrap the database with superadmin credentials.
    Uses SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD from environment.

    Returns:
        dict: Status of superadmin creation
    """
    try:
        mongo_access.create_superadmin()
        return {
            "status": "success",
            "message": "Superadmin initialized successfully",
            "email": os.getenv("SUPERADMIN_EMAIL")
        }
    except Exception as e:  # noqa: BLE001
        logger.error(f"Superadmin initialization failed: {e}")
        return {
            "status": "error",
            "message": str(e)
        }

# --- OpenAPI Schema Generation ---
try:
    openapi_schema = get_openapi(
        title="Manag'IA API",
        version="1.0.0",
        description="API for AI Education Suite",
        routes=app.routes,
    )
    app.openapi_schema = openapi_schema
    logger.info("OpenAPI schema generated successfully")
except Exception as e:  # noqa: BLE001
    logger.error(f"Error generating OpenAPI schema: {e}")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("API_PORT", "8000"))
    logger.info(f"Starting FastAPI server on 0.0.0.0:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
