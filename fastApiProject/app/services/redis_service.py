"""
Couche de service redis Opérations de haut niveau pour les besoins de l'application.

Fournit:
- ImportPreviewService: gère la mise en cache de l'aperçu des importations CSV
- CacheService: Mise en cache générique avec logique métier
"""
import json
from typing import Any

import redis.exceptions
from app.core.config import settings
from app.core.logger import get_logger
from app.core.redis_client import (
    cache_delete,
    cache_exists,
    cache_get,
    cache_import_preview,
    cache_set,
    delete_import_preview,
    get_import_preview,
    get_redis,
    redis_health_check,
)
from app.models.redis_models import ImportPreviewData

logger = get_logger(__name__)


class ImportPreviewService:
    """
    Gère les données d'aperçu des importations CSV dans Redis.

    Flux de travail :
    1. cache_preview() : L'utilisateur télécharge le CSV, l'aperçu est généré et mis en cache dans Redis
    2. get_preview() : L'utilisateur consulte l'aperçu, les données sont récupérées depuis le cache
    3. confirm_import() : L'utilisateur confirme, les données sont supprimées de manière atomique du cache

    Idempotence : GET + DEL atomique dans un seul cycle Redis empêche le double-clic
    pendant la fenêtre de traitement.
    """

    @staticmethod
    def cache_preview(
        import_id: str,
        preview_data: ImportPreviewData,
        ttl: int | None = None
    ) -> bool:
        """
        Met en cache les données d'aperçu des importations.

        Args:
            import_id: ID unique de la session d'importation (UUID recommandé)
            preview_data: Instance du modèle ImportPreviewData
            ttl: Durée de vie en secondes (par défaut 1 heure)

        Returns:
            True si mis en cache avec succès
        """
        try:
            json_str = preview_data.to_redis_json()
            result = cache_import_preview(import_id, json_str, ttl=ttl)

            if result:
                logger.info(
                    f"Aperçu d’importation mis en cache: {import_id} "
                    f"({preview_data.valid_count} valid, {preview_data.invalid_count} invalid)"
                )
            else:
                logger.error(f"Échec de la mise en cache de l'aperçu d’importation: {import_id}")

            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la mise en cache de l'aperçu {import_id}: {e}")
            return False

    @staticmethod
    def get_preview(import_id: str) -> ImportPreviewData | None:
        """
        Récupère et supprime de manière atomique les données d'aperçu des importations (idempotence).

        Utilise le pipeline Redis pour garantir GET + DEL dans le même cycle.
        Si une deuxième requête arrive quelques millisecondes plus tard, renvoie None
        et l'API renvoie HTTP 410 (Gone).

        Args:
            import_id: Unique import session ID

        Returns:
            ImportPreviewData instance or None if not found/already retrieved
        """
        try:
            json_str = get_import_preview(import_id)

            if json_str is None:
                logger.warning(f"Aperçu d’importation introuvable ou déjà récupéré: {import_id}")
                return None

            preview_data = ImportPreviewData.from_redis_json(json_str)
            logger.info(f"Aperçu d’importation récupéré: {import_id}")
            return preview_data
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la récupération de l'aperçu {import_id}: {e}")
            return None

    @staticmethod
    def preview_exists(import_id: str) -> bool:
        """
        Vérifie si l'aperçu de l'importation existe dans le cache.

        Args:
            import_id: Unique import session ID

        Returns:
            True si l'aperçu existe et n'a pas encore été récupéré
        """
        try:
            return cache_exists(import_id, prefix="import")
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la vérification de l'existence de l'aperçu {import_id}: {e}")
            return False

    @staticmethod
    def delete_preview(import_id: str) -> bool:
        """
        Supprime explicitement l'aperçu de l'importation (nettoyage).

        Args:
            import_id: Unique import session ID

        Returns:
            True si supprimé
        """
        try:
            result = delete_import_preview(import_id)
            if result:
                logger.info(f"Aperçu d’importation supprimé: {import_id}")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la suppression de l'aperçu {import_id}: {e}")
            return False


class CacheService:
    """
    Service de mise en cache générique avec TTL et logique métier.
    """

    @staticmethod
    def set_session_cache(session_id: str, session_data: dict[str, Any], ttl: int | None = None) -> bool:
        """
        Met en cache les données de session.

        Args:
            session_id: ObjectId de session sous forme de chaîne
            session_data: Dictionnaire des données de session
            ttl: Durée de vie (par défaut 5 minutes)

        Returns:
            True si mis en cache avec succès
        """
        try:
            if ttl is None:
                ttl = settings.REDIS_SESSION_CACHE_TTL

            json_str = json.dumps(session_data, default=str)
            result = cache_set(session_id, json_str, ttl=ttl, prefix="session")

            if result:
                logger.debug(f"Cached session: {session_id} ({ttl}s)")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la mise en cache de la session {session_id}: {e}")
            return False

    @staticmethod
    def get_session_cache(session_id: str) -> dict[str, Any] | None:
        """
        Récupère les données de session mises en cache.

        Args:
            session_id: ObjectId de session sous forme de chaîne

        Returns:
            Dictionnaire des données de session ou None si non mis en cache
        """
        try:
            json_str = cache_get(session_id, prefix="session")
            if json_str:
                return json.loads(json_str)
            return None
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la récupération du cache de session {session_id}: {e}")
            return None

    @staticmethod
    def invalidate_session_cache(session_id: str) -> bool:
        """
        Supprime la session du cache.

        Args:
            session_id: ObjectId de session sous forme de chaîne

        Returns:
            True si supprimé
        """
        try:
            result = cache_delete(session_id, prefix="session")
            if result:
                logger.debug(f"Cache de session invalidé: {session_id}")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de l'invalidation du cache de session {session_id}: {e}")
            return False

    @staticmethod
    def set_group_cache(group_id: str, group_data: dict[str, Any], ttl: int | None = None) -> bool:
        """
        Met en cache les données du groupe.

        Args:
            group_id: ObjectId de groupe sous forme de chaîne
            group_data: Dictionnaire des données du groupe
            ttl: Durée de vie (par défaut 5 minutes)

        Returns:
            True si mis en cache avec succès
        """
        try:
            if ttl is None:
                ttl = settings.REDIS_GROUP_CACHE_TTL

            json_str = json.dumps(group_data, default=str)
            result = cache_set(group_id, json_str, ttl=ttl, prefix="group")

            if result:
                logger.debug(f"Cached group: {group_id} ({ttl}s)")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la mise en cache du groupe {group_id}: {e}")
            return False

    @staticmethod
    def get_group_cache(group_id: str) -> dict[str, Any] | None:
        """
        Récupère les données du groupe mises en cache.

        Args:
            group_id: ObjectId de groupe sous forme de chaîne

        Returns:
            Dictionnaire des données du groupe ou None si non mis en cache
        """
        try:
            json_str = cache_get(group_id, prefix="group")
            if json_str:
                return json.loads(json_str)
            return None
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la récupération du cache du groupe {group_id}: {e}")
            return None

    @staticmethod
    def invalidate_group_cache(group_id: str) -> bool:
        """
        Supprime le groupe du cache.

        Args:
            group_id: ObjectId de groupe sous forme de chaîne

        Returns:
            True si supprimé
        """
        try:
            result = cache_delete(group_id, prefix="group")
            if result:
                logger.debug(f"Invalidated group cache: {group_id}")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de l'invalidation du cache du groupe {group_id}: {e}")
            return False


class RedisHealthService:
    """Vérification de l'état et diagnostics pour Redis"""

    @staticmethod
    def health_check() -> bool:
        """
        Vérifie l'état de Redis.

        Returns:
            True si Redis est accessible
        """
        return redis_health_check()

    @staticmethod
    def get_info() -> dict[str, Any]:
        """
        Récupère les informations du serveur Redis.

        Returns:
            Dictionnaire avec les statistiques du serveur Redis
        """
        try:
            client = get_redis()
            info = client.info()
            return {
                "status": "ok",
                "version": info.get("redis_version"),
                "uptime_seconds": info.get("uptime_in_seconds"),
                "connected_clients": info.get("connected_clients"),
                "used_memory_mb": info.get("used_memory") / (1024 * 1024) if info.get("used_memory") else 0,
                "keyspace": info.get("keyspace_hits") or 0,
            }
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la récupération des informations: {e}")
            return {"status": "error", "error": str(e)}

    @staticmethod
    def get_stats() -> dict[str, Any]:
        """
        Récupère les statistiques du cache.

        Returns:
            Dictionnaire avec les statistiques du cache
        """
        try:
            client = get_redis()
            info = client.info()
            return {
                "total_keys": client.dbsize(),
                "hits": info.get("keyspace_hits", 0),
                "misses": info.get("keyspace_misses", 0),
                "evicted_keys": info.get("evicted_keys", 0),
                "memory_mb": (info.get("used_memory", 0) / (1024 * 1024)) if info.get("used_memory") else 0,
            }
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Erreur Redis lors de la récupération des statistiques: {e}")
            return {"error": str(e)}
