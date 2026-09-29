"""
Singleton client Redis et fonctions utilitaires.

Fournit :
- Gestion du pool de connexions Redis
- Opérations atomiques pour les données d'aperçu d'import
- Utilitaires de cache avec TTL
- Transactions basées sur des sessions
"""

import redis
import redis.exceptions
from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)


class RedisClient:
    """Pool de connexions Redis en singleton"""
    _instance: redis.Redis | None = None

    @classmethod
    def get_client(cls) -> redis.Redis:
        """Récupère ou crée la connexion Redis"""
        if cls._instance is None:
            try:
                cls._instance = redis.from_url(
                    settings.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=10,
                    socket_keepalive=True,
                    retry_on_timeout=True
                )
                # Teste la connexion
                cls._instance.ping()
                logger.info(f"Redis connecté : {settings.REDIS_HOST}:{settings.REDIS_PORT}")
            except (redis.exceptions.RedisError, ConnectionError) as e:
                logger.error(f"Échec de la connexion Redis : {type(e).__name__}: {e}")
                raise
        return cls._instance

    @classmethod
    def close(cls) -> None:
        """Ferme la connexion Redis"""
        if cls._instance:
            cls._instance.close()
            cls._instance = None
            logger.info("Connexion Redis fermée")


def get_redis() -> redis.Redis:
    """Récupère l'instance du client Redis"""
    return RedisClient.get_client()


# Opérations de cache pour l'aperçu d'import
def cache_import_preview(import_id: str, preview_data: str, ttl: int | None = None) -> bool:
    """
    Met en cache les données d'aperçu d'import avec une écriture atomique.

    Args:
        import_id: ID unique de la session d'import
        preview_data: Chaîne JSON de ImportPreviewData
        ttl: Durée de vie en secondes (par défaut REDIS_IMPORT_PREVIEW_TTL)

    Returns:
        True si l'enregistrement a réussi
    """
    if ttl is None:
        ttl = settings.REDIS_IMPORT_PREVIEW_TTL

    try:
        client = get_redis()
        key = f"import:{import_id}"
        result = client.set(key, preview_data, ex=ttl)
        logger.debug(f"Aperçu d'import mis en cache : {key} (ttl={ttl}s)")
        return result
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de l'écriture Redis pour key={key!r} : {type(e).__name__}: {e}")
        return False


def get_import_preview(import_id: str) -> str | None:
    """
    Récupère puis supprime atomiquement les données d'aperçu d'import (idempotence).

    CRITIQUE : utilise un pipeline pour garantir que GET et DEL s'exécutent dans le même cycle Redis.
    Cela évite la fenêtre de traitement en cas de double clic.

    Args:
        import_id: ID unique de la session d'import

    Returns:
        Chaîne JSON des données d'aperçu, ou None si introuvable/déjà récupéré
    """
    try:
        client = get_redis()
        key = f"import:{import_id}"

        # GET + DEL atomique dans un seul pipeline
        pipe = client.pipeline()
        pipe.get(key)
        pipe.delete(key)
        results = pipe.execute()

        preview_data = results[0]
        if preview_data:
            logger.debug(f"Aperçu d'import récupéré et supprimé : {key}")
        else:
            logger.warning(f"Aperçu d'import introuvable ou déjà récupéré : {key}")

        return preview_data
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec du pipeline Redis pour key={key!r} : {type(e).__name__}: {e}")
        return None


def delete_import_preview(import_id: str) -> bool:
    """
    Supprime explicitement les données d'aperçu d'import.

    Args:
        import_id: ID unique de la session d'import

    Returns:
        True si supprimé
    """
    try:
        client = get_redis()
        key = f"import:{import_id}"
        result = client.delete(key)
        if result:
            logger.debug(f"Aperçu d'import supprimé : {key}")
        return result > 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de la suppression Redis pour key={key!r} : {type(e).__name__}: {e}")
        return False


# Opérations de cache générales
def cache_set(key: str, value: str, ttl: int | None = None, prefix: str = "cache") -> bool:
    """
    Enregistre une valeur en cache avec un TTL.

    Args:
        key: Clé de cache (sera préfixée par prefix:)
        value: Chaîne JSON ou chaîne simple
        ttl: Durée de vie en secondes
        prefix: Préfixe de la clé de cache

    Returns:
        True si l'enregistrement a réussi
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        result = client.set(full_key, value, ex=ttl)
        return result
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de l'écriture Redis pour key={full_key!r} : {type(e).__name__}: {e}")
        return False


def cache_get(key: str, prefix: str = "cache") -> str | None:
    """
    Récupère une valeur en cache.

    Args:
        key: Clé de cache
        prefix: Préfixe de la clé de cache

    Returns:
        Valeur mise en cache, ou None si introuvable
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        return client.get(full_key)
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de la lecture Redis pour key={full_key!r} : {type(e).__name__}: {e}")
        return None


def cache_delete(key: str, prefix: str = "cache") -> bool:
    """
    Supprime une valeur en cache.

    Args:
        key: Clé de cache
        prefix: Préfixe de la clé de cache

    Returns:
        True si supprimé
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        result = client.delete(full_key)
        return result > 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de la suppression Redis pour key={full_key!r} : {type(e).__name__}: {e}")
        return False


def cache_exists(key: str, prefix: str = "cache") -> bool:
    """
    Vérifie si une clé de cache existe.

    Args:
        key: Clé de cache
        prefix: Préfixe de la clé de cache

    Returns:
        True si la clé existe
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        return client.exists(full_key) > 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de la vérification Redis pour key={full_key!r} : {type(e).__name__}: {e}")
        return False


def cache_increment(key: str, amount: int = 1, prefix: str = "cache") -> int | None:
    """
    Incrémente un compteur en cache.

    Args:
        key: Clé de cache
        amount: Montant de l'incrément
        prefix: Préfixe de la clé de cache

    Returns:
        Nouvelle valeur du compteur, ou None en cas d'erreur
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        return client.incrby(full_key, amount)
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de l'incrémentation Redis pour key={full_key!r} : {type(e).__name__}: {e}")
        return None


# Opérations groupées
def cache_mget(keys: list, prefix: str = "cache") -> dict[str, str | None]:
    """
    Récupère plusieurs valeurs en cache.

    Args:
        keys: Liste de clés de cache
        prefix: Préfixe de la clé de cache

    Returns:
        Dictionnaire associant les clés aux valeurs (None si introuvable)
    """
    try:
        client = get_redis()
        full_keys = []
        for k in keys:
            full_keys.append(f"{prefix}:{k}")
        values = client.mget(full_keys)
        return dict(zip(keys, values))
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec du mget Redis pour keys={keys} : {type(e).__name__}: {e}")
        result_dict = {}
        for k in keys:
            result_dict[k] = None
        return result_dict


def cache_mset(data: dict[str, str], ttl: int | None = None, prefix: str = "cache") -> bool:
    """
    Enregistre plusieurs valeurs en cache (sans TTL par clé, toutes partagent le même TTL).

    Args:
        data: Dictionnaire de paires clé/valeur
        ttl: Durée de vie en secondes (appliquée à toutes)
        prefix: Préfixe de la clé de cache

    Returns:
        True si toutes les écritures ont réussi
    """
    try:
        client = get_redis()

        # Construit les clés complètes
        pipe = client.pipeline()
        for k, v in data.items():
            full_key = f"{prefix}:{k}"
            pipe.set(full_key, v, ex=ttl)

        results = pipe.execute()
        return all(results)
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec du mset Redis : {type(e).__name__}: {e}")
        return False


# Opérations basées sur un motif
def cache_delete_pattern(pattern: str, prefix: str = "cache") -> int:
    """
    Supprime toutes les clés correspondant au motif.

    Args:
        pattern: Motif de clé Redis (ex. : "session:*")
        prefix: Préfixe de clé de cache à ajouter

    Returns:
        Nombre de clés supprimées
    """
    try:
        client = get_redis()
        full_pattern = f"{prefix}:{pattern}"
        keys = client.keys(full_pattern)
        if keys:
            return client.delete(*keys)
        return 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec du keys/delete Redis pour pattern={full_pattern!r} : {type(e).__name__}: {e}")
        return 0


# Vérification de santé
def redis_health_check() -> bool:
    """
    Vérifie l'état de santé de la connexion Redis.

    Returns:
        True si Redis est accessible
    """
    try:
        client = get_redis()
        return client.ping()
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Échec de la vérification de santé Redis : {type(e).__name__}: {e}")
        return False
