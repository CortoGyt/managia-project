import json
import os

import redis
from app.core.logger import get_logger

logger = get_logger(__name__)


class PreferenceCache:
    """Cache basé sur Redis pour les préférences de modèles par organisme."""

    def __init__(self):
        self.redis_client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            decode_responses=True,
            socket_timeout=2,
            socket_connect_timeout=2
        )
        self.ttl = 600  # 10 minutes

    def obtenir_modeles_autorises(self, org_id: str) -> list[str] | None:
        """Récupère depuis le cache. Renvoie None en cas d'échec ou d'erreur."""
        try:
            cached = self.redis_client.get(f"prefs:{org_id}")
            if cached:
                return json.loads(cached)
        except redis.RedisError:
            logger.warning(f"Échec de la connexion Redis pour l'organisme {org_id}")
        except json.JSONDecodeError:
            logger.error(f"Cache corrompu pour l'organisme {org_id}")
        return None

    def definir_modeles_autorises(self, org_id: str, models: list[str]) -> None:
        """Enregistre dans le cache avec un TTL. Échoue proprement si Redis est indisponible."""
        try:
            self.redis_client.set(
                f"prefs:{org_id}",
                json.dumps(models),
                ex=self.ttl
            )
        except redis.RedisError:
            logger.warning(f"Impossible de mettre en cache les préférences pour l'organisme {org_id}. Poursuite sans cache.")
            # Poursuit quand même, la base sera interrogée la prochaine fois

    def invalider(self, org_id: str) -> None:
        """Invalidation manuelle (pour vider le cache lors des mises à jour de préférences)."""
        try:
            self.redis_client.delete(f"prefs:{org_id}")
            logger.info(f"Cache invalidé pour l'organisme {org_id}")
        except redis.RedisError:
            logger.warning(f"Impossible d'invalider le cache pour l'organisme {org_id}")


# Instance singleton
cache = PreferenceCache()
