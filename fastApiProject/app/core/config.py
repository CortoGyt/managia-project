import os
from typing import Optional

from dotenv import load_dotenv
from pydantic import SecretStr, ConfigDict
from pydantic_settings import BaseSettings


env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.env')
load_dotenv(env_path)


class Settings(BaseSettings):
    """
    Classe de configuration pour les paramètres de l'application.

    Attributs :
        SECRET_KEY (SecretStr) : La clé secrète pour le chiffrement.
        ALGORITHM (str) : L'algorithme de chiffrement JWT.
        ACCESS_TOKEN_EXPIRE_MINUTES (int) : La durée de validité du token d'accès.
        MONGO_DB_USERNAME (str) : Le nom d'utilisateur de la base de données MongoDB.
        MONGO_DB_PASSWORD (str) : Le mot de passe de la base de données MongoDB.
        MONGO_DB_NAME (str) : Le nom de la base de données MongoDB.
        OPENAI_API_KEY (Optional[str]) : La clé d'API OpenAI (si nécessaire).
        OPENAI_ORG (Optional[str]) : L'organisation OpenAI (si nécessaire).
        REPLICATE_API_KEY (Optional[str]) : La clé d'API Replicate (si nécessaire).
        MAILGUN_API_KEY (Optional[str]) : La clé d'API Mailgun (si nécessaire).

    """

    ENV: str = os.getenv("ENV", "development")

    SECRET_KEY: SecretStr = SecretStr(os.getenv("SECRET_KEY", "change_this_in_production"))
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    @property
    def COOKIE_SECURE(self) -> bool:
        return self.ENV == "production"

    @property
    def COOKIE_SAMESITE(self) -> str:
        return "none" if self.ENV == "production" else "lax"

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
