from fastapi import status

from app.core.exceptions import AppException

MESSAGE_CONFIGURATION_INVALIDE = "Ce modèle est indisponible : configuration invalide"


class AIModelFactoryError(AppException):
    """Exception de base pour les erreurs liées à la Factory.

    C'est une AppException : le gestionnaire d'erreurs de l'application renvoie une réponse JSON propre, avec les
    en-têtes CORS, au lieu d'un 500 brut. Le message montré au client est générique ; le détail (modèle, champ
    manquant) n'est que dans les journaux.
    """


class ModelNotFoundError(AIModelFactoryError):
    """Levée lorsqu'un modèle demandé n'existe pas en base de données, ou n'est pas actif."""

    def __init__(self, message: str = "Le modèle spécifié est introuvable."):
        super().__init__(
            message="Modèle introuvable ou désactivé",
            status_code=status.HTTP_404_NOT_FOUND,
            log_details=message,
        )


class UnsupportedModelTypeError(AIModelFactoryError):
    """Levée lorsqu'un type de modèle (ex: 'audio') n'est pas encore géré."""

    def __init__(self, model_type: str):
        super().__init__(
            message=MESSAGE_CONFIGURATION_INVALIDE,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            log_details=f"Le type de modèle '{model_type}' n'est pas supporté par la Factory.",
        )


class ModelConfigurationError(AIModelFactoryError):
    """Levée lorsque le document de configuration d'un modèle n'a pas un champ obligatoire (ex: endpoint)."""

    def __init__(self, model_id: str | None, champ_manquant: str):
        super().__init__(
            message=MESSAGE_CONFIGURATION_INVALIDE,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            log_details=f"Configuration incomplète du modèle {model_id!r} : champ manquant {champ_manquant!r}.",
        )
