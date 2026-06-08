class AIModelFactoryError(Exception):
    """Exception de base pour les erreurs liées à la Factory."""
    pass

class ModelNotFoundError(AIModelFactoryError):
    """Levée lorsqu'un modèle demandé n'existe pas en base de données."""
    def __init__(self, message: str = "Le modèle spécifié est introuvable."):
        self.message = message
        super().__init__(self.message)

class UnsupportedModelTypeError(AIModelFactoryError):
    """Levée lorsqu'un type de modèle (ex: 'audio') n'est pas encore géré."""
    def __init__(self, model_type: str):
        self.message = f"Le type de modèle '{model_type}' n'est pas supporté par la Factory."
        super().__init__(self.message)
