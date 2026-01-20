from abc import ABC, abstractmethod

class ModelConfigRepository(ABC):
    """
    Interface abstraite pour accéder aux configurations des modèles.

    Implémentations concrètes peuvent être basées sur MongoDB, fichiers JSON, 
    ou tout autre stockage de configuration.
    """
    @abstractmethod
    async def get_by_id(self, model_id: str) -> dict:
        """
        Récupère la configuration d'un modèle par son identifiant.

        Args:
            model_id (str): Identifiant unique du modèle.

        Returns:
            dict: Configuration du modèle.
        """
        pass
