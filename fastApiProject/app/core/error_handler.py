"""
Gestion centralisée des erreurs et mise en forme des réponses pour l'application FastAPI.

Ce module fournit une gestion des erreurs cohérente sur tous les endpoints, garantissant :
- Une journalisation détaillée pour le débogage
- Des messages d'erreur sûrs et génériques pour les clients
- La prévention des fuites d'information
- Un format de réponse d'erreur standardisé
"""

from typing import Any

from app.core.exceptions import AppException
from app.core.logger import get_logger
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = get_logger(__name__)


class ErrorResponse:
    """Format de réponse d'erreur standardisé pour les clients de l'API."""

    @staticmethod
    def format(
        error_type: str,
        message: str,
        status_code: int,
        request_id: str | None = None,
        additional_info: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """
        Formate une réponse d'erreur.

        Args:
            error_type: Type d'erreur (ex. : 'validation_error', 'not_found')
            message: Message d'erreur convivial pour l'utilisateur
            status_code: Code de statut HTTP
            request_id: ID de requête optionnel pour le suivi
            additional_info: Contexte supplémentaire optionnel pour le client

        Returns:
            Dictionnaire de réponse d'erreur formaté
        """
        response = {
            "error": error_type,
            "message": message,
            "status": status_code
        }

        if request_id:
            response["request_id"] = request_id

        if additional_info:
            response.update(additional_info)

        return response


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    Gestionnaire d'exceptions global pour AppException et ses sous-classes.

    Journalise les informations d'erreur détaillées en interne tout en renvoyant
    un message sûr et convivial au client.
    """
    request_id = request.headers.get("X-Request-ID", "unknown")

    # Journalise tous les détails en interne pour le débogage
    logger.error(
        f"Erreur applicative [request_id={request_id}] : {exc.log_details}",
        exc_info=None
    )

    # Renvoie une réponse sûre au client
    error_response = ErrorResponse.format(
        error_type=exc.__class__.__name__,
        message=exc.message,
        status_code=exc.status_code,
        request_id=request_id
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=error_response
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:
    """
    Gestionnaire pour les erreurs de validation Pydantic.

    Extrait les informations de validation pertinentes sans exposer
    la structure interne ni de données sensibles.
    """
    request_id = request.headers.get("X-Request-ID", "unknown")

    # Journalise les erreurs de validation détaillées
    logger.error(
        f"Erreur de validation [request_id={request_id}] : {len(exc.errors())} erreur(s) dans la requête sur {request.url.path}"
    )

    # Extrait les erreurs de champ pour la réponse au client
    field_errors = []
    for error in exc.errors():
        logger.error(
            f"Erreur de validation de champ : loc={error['loc']} msg={error['msg']} type={error['type']}"
        )

        # Construit une erreur de champ conviviale
        loc_parts = []
        for loc in error['loc']:
            loc_parts.append(str(loc))
        field_path = " → ".join(loc_parts)
        field_errors.append({
            "field": field_path,
            "message": error['msg'],
            "type": error['type']
        })

    # Renvoie la réponse avec les détails au niveau des champs
    error_response = ErrorResponse.format(
        error_type="validation_error",
        message=f"Requête invalide : {len(exc.errors())} erreur(s) de validation",
        status_code=422,
        request_id=request_id,
        additional_info={"errors": field_errors}
    )

    return JSONResponse(
        status_code=422,
        content=error_response
    )


def log_security_event(event_type: str, user_identifier: str, **details):
    """
    Journalise les événements liés à la sécurité sans exposer d'informations sensibles.

    Args:
        event_type: Type d'événement de sécurité (ex. : 'failed_login', 'unauthorized_access')
        user_identifier: Identifiant de l'utilisateur (email, nom d'utilisateur ou ID)
        **details: Contexte supplémentaire non sensible sur l'événement
    """
    detail_parts = []
    for k, v in details.items():
        detail_parts.append(f"{k}={v}")
    logger.warning(
        f"Événement de sécurité [{event_type}] : user_id_hash={hash(user_identifier) % 10000} | {' | '.join(detail_parts)}"
    )


def log_database_error(operation: str, collection: str, **context):
    """
    Journalise les erreurs de base de données avec du contexte pour le débogage.

    Évite de journaliser les données réelles, ne journalise que l'opération et le contexte.

    Args:
        operation: Type d'opération (ex. : 'insert', 'find', 'update')
        collection: Nom de la collection
        **context: Contexte supplémentaire (horodatages, compteurs, etc.)
    """
    context_parts = []
    for k, v in context.items():
        context_parts.append(f"{k}={v}")
    logger.error(
        f"Erreur de base de données : opération={operation}, collection={collection} | {' | '.join(context_parts)}"
    )


def log_file_operation(operation: str, filename: str | None = None, size: int | None = None, **context):
    """
    Journalise les opérations sur fichier en toute sécurité.

    Args:
        operation: Type d'opération (ex. : 'upload', 'parse', 'process')
        filename: Nom de fichier d'origine (nettoyé)
        size: Taille du fichier en octets
        **context: Contexte supplémentaire
    """
    sanitized_filename = filename.split('\\')[-1].split('/')[-1] if filename else "unknown"
    log_parts = [f"operation={operation}", f"filename={sanitized_filename}"]

    if size:
        log_parts.append(f"size_bytes={size}")

    for k, v in context.items():
        log_parts.append(f"{k}={v}")

    logger.info(f"Opération sur fichier : {' | '.join(log_parts)}")


# Correspondance entre types d'erreur et codes de statut de réponse appropriés
ERROR_STATUS_CODES = {
    "validation": 400,
    "authentication": 401,
    "authorization": 403,
    "not_found": 404,
    "conflict": 409,
    "internal_error": 500,
    "external_service": 503,
}
