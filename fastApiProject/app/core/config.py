import os
from typing import Optional

from dotenv import load_dotenv
from pydantic import SecretStr, ConfigDict
from pydantic_settings import BaseSettings


env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.env')
load_dotenv(env_path)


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
    """Load model configuration from model_config.json"""
    import json
    config_path = os.path.join(os.path.dirname(__file__), '..', 'connector', 'model_config.json')

    if not os.path.exists(config_path):
        raise FileNotFoundError(f"model_config.json not found at {config_path}")

    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)
