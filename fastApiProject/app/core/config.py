import os

from app.core.logger import get_logger
from dotenv import dotenv_values
from pydantic import ConfigDict, SecretStr
from pydantic_settings import BaseSettings

logger = get_logger(__name__)


def _load_layered_env() -> None:
    """Charge les fichiers d'environnement en couches sans écraser les variables d'environnement réelles du processus.

    Priorité (de la plus haute à la plus basse) :
    1) Variables d'environnement existantes du processus (docker, exports shell, CI)
    2) .env.<APP_ENV> (ex. : .env.dev / .env.prod)
    3) .env partagé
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
    """Paramètres de l'application, chargés depuis les variables d'environnement.

    Autorité : la variable APP_ENV (dev ou prod) dérive automatiquement les paramètres associés.
    Si APP_ENV n'est pas défini, la variable ENV est utilisée pour la compatibilité ascendante.
    """

    # Source unique de vérité pour l'environnement
    APP_ENV: str = os.getenv("APP_ENV", "dev")  # dev ou prod
    ENV: str = os.getenv("ENV", "development")

    # HTTPS_ENABLED dérivé automatiquement de APP_ENV s'il n'est pas défini explicitement
    @property
    def HTTPS_ENABLED(self) -> bool:
        explicit = os.getenv("HTTPS_ENABLED", "").lower()
        if explicit in ("true", "false"):
            return explicit == "true"
        # Dérive automatiquement de APP_ENV : prod → https, dev → http
        return self.APP_ENV == "prod"

    SECRET_KEY: SecretStr = SecretStr(os.getenv("SECRET_KEY", "change_this_in_production"))
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    @property
    def COOKIE_SECURE(self) -> bool:
        return self.HTTPS_ENABLED

    @property
    def COOKIE_SAMESITE(self) -> str:
        # Le front et l'API sont sur le même site (nginx, /api) : "lax" suffit et évite l'envoi du cookie depuis d'autres sites
        return "lax"

    MONGO_DB_USERNAME: str = os.getenv("MONGO_USERNAME")
    MONGO_DB_PASSWORD: str = os.getenv("MONGO_PASSWORD")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB")
    MONGO_HOST: str = os.getenv("MONGO_HOST", "mongodb")

    # Configuration Redis pour le cache et l'aperçu d'import
    REDIS_HOST: str = os.getenv("REDIS_HOST", "redis")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str | None = os.getenv("REDIS_PASSWORD")
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))

    @property
    def REDIS_URL(self) -> str:
        """Construit l'URL de connexion Redis"""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Durées de vie du cache Redis (en secondes)
    REDIS_IMPORT_PREVIEW_TTL: int = 3600  # 1 heure pour les données d'aperçu d'import CSV
    REDIS_SESSION_CACHE_TTL: int = 300    # 5 minutes pour le cache de session
    REDIS_GROUP_CACHE_TTL: int = 300      # 5 minutes pour le cache de groupe

    EDEN_API_KEY: str | None = os.getenv("EDEN_API_KEY")

    SUPERADMIN_EMAIL: str | None = os.getenv("SUPERADMIN_EMAIL")
    SUPERADMIN_PASSWORD: str | None = os.getenv("SUPERADMIN_PASSWORD")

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
    IMGBB_API_KEY: str | None = os.getenv("IMGBB_API_KEY")

    model_config = ConfigDict(extra="allow", env_file=".env")

settings = Settings()

_secret = settings.SECRET_KEY.get_secret_value()
if not _secret or _secret == "change_this_in_production":
    raise RuntimeError("La variable d'environnement SECRET_KEY n'est pas définie ou a la valeur par défaut. Définissez un secret fort dans .env.")

if not settings.MONGO_DB_USERNAME or not settings.MONGO_DB_PASSWORD or not settings.MONGO_DB_NAME:
    raise RuntimeError("MONGO_USERNAME, MONGO_PASSWORD et MONGO_DB doivent être définis dans les variables d'environnement.")


def load_model_config() -> dict:
    """Charge la configuration des modèles depuis models_config.json (avec repli sur l'ancien format).

    Renvoie des valeurs par défaut sensées si le fichier est introuvable (pour les tests/CI où les
    modèles sont directement injectés dans MongoDB).
    """
    import json

    connector_dir = os.path.join(os.path.dirname(__file__), '..', 'connector')
    preferred_path = os.path.join(connector_dir, 'models_config.json')
    legacy_path = os.path.join(connector_dir, 'model_config.json')

    config_path = preferred_path if os.path.exists(preferred_path) else legacy_path

    if not os.path.exists(config_path):
        # Renvoie les valeurs par défaut pour les environnements test/CI où les modèles sont injectés dans MongoDB
        logger.warning(
            f"models_config.json introuvable à {preferred_path}. "
            "Renvoi de valeurs par défaut vides (les modèles devraient être disponibles dans MongoDB)."
        )
        return {"defaults": {}}

    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)
