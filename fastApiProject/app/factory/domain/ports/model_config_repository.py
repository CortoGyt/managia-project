from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

class ModelConfigRepository(ABC):
    """
    Interface (Port) définissant comment accéder aux configurations des modèles.
    Suit le principe d'Inversion de Dépendance (DIP).
    """
    
    @abstractmethod
    async def get_by_id(self, model_id: str) -> Optional[Dict[str, Any]]:
        """Récupère la config par son identifiant unique (ex: ObjectId)."""
        pass

    @abstractmethod
    async def get_by_path(self, model_path: str) -> Optional[Dict[str, Any]]:
        """Récupère la config par son chemin technique (ex: 'openai/gpt-4o')."""
        pass