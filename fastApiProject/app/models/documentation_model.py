from pydantic import BaseModel


class DocDisplay(BaseModel):
    """Modèle de document pour les réponses de l'API."""
    title: str
    url: str
    description: str
    categorie: str
