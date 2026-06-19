import os
from typing import Optional

from dotenv import dotenv_values
from pydantic import SecretStr, ConfigDict
from pydantic_settings import BaseSettings
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)


def _load_layered_env() -> None:
    """Load layered env files without overriding real process env.

    Priority (highest to lowest):
    1) Existing process env (docker, shell exports, CI)
    2) .env.<APP_ENV> (e.g. .env.dev / .env.prod)
    3) Shared .env
    """
    project_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
    shared_env_path = os.path.join(project_root, '.env')

    shared_values = {}
    if os.path.exists(shared_env_path):
        shared_values = dotenv_values(shared_env_path)

    app_env = (os.getenv("APP_ENV") or shared_values.get("APP_ENV") or "dev").strip().lower()
    specific_env_path = os.path.join(project_root, f'.env.{app_env}')

    specific_values = {}
    if os.path.exists(specific_env_path):
        specific_values = dotenv_values(specific_env_path)

    merged_values = {}
    merged_values.update(shared_values)
    merged_values.update(specific_values)

    for key, value in merged_values.items():
        if value is None:
            continue
        if key not in os.environ:
            os.environ[key] = str(value)


_load_layered_env()


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Authority: APP_ENV variable (dev or prod) auto-derives related settings.
    If APP_ENV not set, ENV variable used for backward compatibility.
    """

    # Single source of truth for environment
    APP_ENV: str = os.getenv("APP_ENV", "dev")  # dev or prod
    ENV: str = os.getenv("ENV", "development")

    # HTTPS_ENABLED auto-derived from APP_ENV if not explicitly set
    @property
    def HTTPS_ENABLED(self) -> bool:
        explicit = os.getenv("HTTPS_ENABLED", "").lower()
        if explicit in ("true", "false"):
            return explicit == "true"
        # Auto-derive from APP_ENV: prod → https, dev → http
        return self.APP_ENV == "prod"

    SECRET_KEY: SecretStr = SecretStr(os.getenv("SECRET_KEY", "change_this_in_production"))
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    @property
    def COOKIE_SECURE(self) -> bool:
        return self.HTTPS_ENABLED

    @property
    def COOKIE_SAMESITE(self) -> str:
        return "none" if self.HTTPS_ENABLED else "lax"

    MONGO_DB_USERNAME: str = os.getenv("MONGO_USERNAME")
    MONGO_DB_PASSWORD: str = os.getenv("MONGO_PASSWORD")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB")
    MONGO_HOST: str = os.getenv("MONGO_HOST", "mongodb")

    # Redis configuration for caching and import preview
    REDIS_HOST: str = os.getenv("REDIS_HOST", "redis")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD")
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))

    @property
    def REDIS_URL(self) -> str:
        """Build Redis connection URL"""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Redis cache TTLs (in seconds)
    REDIS_IMPORT_PREVIEW_TTL: int = 3600  # 1 hour for CSV import preview data
    REDIS_SESSION_CACHE_TTL: int = 300    # 5 minutes for session cache
    REDIS_GROUP_CACHE_TTL: int = 300      # 5 minutes for group cache

    EDEN_API_KEY: Optional[str] = os.getenv("EDEN_API_KEY")

    SUPERADMIN_EMAIL: Optional[str] = os.getenv("SUPERADMIN_EMAIL")
    SUPERADMIN_PASSWORD: Optional[str] = os.getenv("SUPERADMIN_PASSWORD")

    # OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    # OPENAI_ORG: Optional[str] = os.getenv("OPENAI_ORG")

    # REPLICATE_API_KEY: Optional[str] = os.getenv("REPLICATE_KEY")

    # MAILGUN_API_KEY: Optional[str] = os.getenv("MAILGUN_API_KEY")

    # Modèles EdenAI
    # image
    EDEN_IMAGE_RESOLUTION_DEFAULT: str = "1024x1024"
    #video
    EDEN_VIDEO_MODEL_DEFAULT: str = "video/generation/openai/sora"

    #Hebegerement des images :
    IMGBB_API_KEY: Optional[str] = os.getenv("IMGBB_API_KEY")

    model_config = ConfigDict(extra="allow", env_file=".env")

settings = Settings()

_secret = settings.SECRET_KEY.get_secret_value()
if not _secret or _secret == "change_this_in_production":
    raise RuntimeError("SECRET_KEY env var is not set or left as default. Set a strong secret in .env.")

if not settings.MONGO_DB_USERNAME or not settings.MONGO_DB_PASSWORD or not settings.MONGO_DB_NAME:
    raise RuntimeError("MONGO_USERNAME, MONGO_PASSWORD, and MONGO_DB must be set in environment variables.")


def load_model_config() -> dict:
    """Load model configuration from models_config.json (with legacy fallback).

    Returns sensible defaults if file not found (for tests/CI where models are
    seeded directly into MongoDB).
    """
    import json

    connector_dir = os.path.join(os.path.dirname(__file__), '..', 'connector')
    preferred_path = os.path.join(connector_dir, 'models_config.json')
    legacy_path = os.path.join(connector_dir, 'model_config.json')

    config_path = preferred_path if os.path.exists(preferred_path) else legacy_path

    if not os.path.exists(config_path):
        # Return defaults for test/CI environments where models are seeded in MongoDB
        logger.warning(
            f"models_config.json not found at {preferred_path}. "
            "Returning empty defaults (models should be available in MongoDB)."
        )
        return {"defaults": {}}

    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)
