"""
Classes d'exception personnalisées pour l'application FastAPI.

Ces exceptions sont conçues pour fournir une gestion des erreurs cohérente dans toute l'application
tout en évitant les fuites d'information vers les clients. Toutes les exceptions journalisent des
informations détaillées en interne mais renvoient des messages nettoyés aux utilisateurs de l'API.
"""

from fastapi import HTTPException, status


class AppException(Exception):
    """Classe d'exception de base pour les erreurs applicatives."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail: str | None = None,
        log_details: str | None = None
    ):
        """
        Initialise une exception applicative.

        Args:
            message: Message d'erreur convivial (sûr à exposer aux clients de l'API)
            status_code: Code de statut HTTP à renvoyer
            detail: Alias de message (pour la compatibilité FastAPI)
            log_details: Message d'erreur détaillé pour la journalisation interne (exclu de la réponse API)
        """
        self.message = message or detail
        self.status_code = status_code
        self.log_details = log_details or message
        super().__init__(self.log_details)

    def to_http_exception(self) -> HTTPException:
        """Convertit en HTTPException FastAPI avec un detail nettoyé."""
        return HTTPException(
            status_code=self.status_code,
            detail=self.message  # Seul le message convivial est exposé
        )


class ValidationException(AppException):
    """Levée quand la validation des entrées échoue."""

    def __init__(self, message: str, log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            log_details=log_details or message
        )


class AuthenticationException(AppException):
    """Levée quand l'authentification échoue."""

    def __init__(self, message: str = "Échec de l'authentification", log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            log_details=log_details or message
        )


class AuthorizationException(AppException):
    """Levée quand l'utilisateur n'a pas les permissions requises."""

    def __init__(self, message: str = "Permissions insuffisantes", log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            log_details=log_details or message
        )


class ResourceNotFoundException(AppException):
    """Levée quand une ressource demandée est introuvable."""

    def __init__(self, resource_type: str = "Resource", log_details: str | None = None):
        message = f"{resource_type} not found"
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            log_details=log_details or message
        )


class DuplicateResourceException(AppException):
    """Levée lors d'une tentative de création d'une ressource en doublon."""

    def __init__(self, resource_type: str = "Resource", log_details: str | None = None):
        message = f"{resource_type} already exists"
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            log_details=log_details or message
        )


class DatabaseException(AppException):
    """Levée quand les opérations de base de données échouent."""

    def __init__(self, message: str = "Échec de l'opération en base de données", log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            log_details=log_details or message
        )


class ExternalServiceException(AppException):
    """Levée quand les appels à un service externe échouent."""

    def __init__(self, service_name: str, log_details: str | None = None):
        message = "Service externe temporairement indisponible"
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            log_details=f"{service_name} a échoué : {log_details}" if log_details else f"{service_name} a échoué"
        )


class InvalidFileException(AppException):
    """Levée quand le téléversement/traitement de fichier échoue."""

    def __init__(self, message: str, log_details: str | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            log_details=log_details or message
        )


# Correspondance d'exceptions pour les scénarios courants
EXCEPTION_MAP = {
    "email_exists": DuplicateResourceException("Email", "Tentative de création d'un utilisateur avec un email déjà existant"),
    "user_not_found": ResourceNotFoundException("User"),
    "session_not_found": ResourceNotFoundException("Session"),
    "auth_failed": AuthenticationException("Identifiants invalides"),
    "not_configured": AuthenticationException(
        "Compte non configuré",
        "Tentative de connexion avec un compte non configuré"
    ),
    "account_disabled": AuthorizationException("Compte désactivé"),
}
