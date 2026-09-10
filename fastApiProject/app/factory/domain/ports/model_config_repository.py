from abc import ABC, abstractmethod
from typing import Any


class ModelConfigRepository(ABC):
    """
    Interface (Port) définissant comment accéder aux configurations des modèles.
    Suit le principe d'Inversion de Dépendance (DIP).
    """

    @abstractmethod
    async def get_by_id(self, model_id: str) -> dict[str, Any] | None:
        """Récupère la config par son identifiant unique (ex: ObjectId)."""

    @abstractmethod
    async def get_by_path(self, model_path: str) -> dict[str, Any] | None:
        """Récupère la config par son chemin technique (ex: 'openai/gpt-4o')."""
