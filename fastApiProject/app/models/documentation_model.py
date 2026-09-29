from pydantic import BaseModel


class DocBase(BaseModel):
    """
    Model de base pour une entrée de documentation.

    Attributes:
        title: Titre du document.
        url: URL où le document peut être consulté.
        avatar: Avatar/icône associé au document.
        description: Brève description du document.
        categorie: Catégorie à laquelle le document appartient.
    """
    title: str
    url: str
    avatar: str
    description: str
    categorie: str


class DocDisplay(BaseModel):
    """Modèle de document pour les réponses de l'API."""
    title: str
    url: str
    description: str
    categorie: str
