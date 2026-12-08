"""Validation des listes renvoyées au front, document par document."""

from typing import Any, TypeVar

from app.core.logger import get_logger
from pydantic import BaseModel, ValidationError

logger = get_logger(__name__)

M = TypeVar("M", bound=BaseModel)


def garder_documents_valides(documents: list[dict[str, Any]], modele: type[M], nature: str) -> list[M]:
    """
    Valide chaque document avec le modèle de réponse et écarte ceux qui sont incomplets.

    Sans cela, FastAPI valide la liste d'un bloc : un seul document mal formé donne une erreur 500
    et l'utilisateur ne voit plus rien. Ici, le document fautif est journalisé et les autres s'affichent.

    Args:
        documents: Documents MongoDB (l'_id est converti en chaîne).
        modele: Modèle Pydantic de la réponse (ex. : ImageResponse).
        nature: Nom utilisé dans le journal (ex. : "Image").

    Returns:
        Les documents valides, dans leur ordre d'origine.
    """
    valides: list[M] = []
    for document in documents:
        if "_id" in document:
            document["_id"] = str(document["_id"])
        try:
            valides.append(modele.model_validate(document))
        except ValidationError as erreur:
            champs = sorted({".".join(str(p) for p in e["loc"]) for e in erreur.errors()})
            logger.warning(
                "%s %s écartée de la liste : document incomplet (champs : %s)",
                nature, document.get("_id"), ", ".join(champs),
            )
    return valides
