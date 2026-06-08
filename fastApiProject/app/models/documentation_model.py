from pydantic import BaseModel


class DocBase(BaseModel):
    """
    Base model for a documentation entry.

    Attributes:
        title: Title of the document.
        url: URL where the document can be accessed.
        avatar: Avatar/icon associated with the document.
        description: Short description of the document.
        categorie: Category the document belongs to.
    """
    title: str
    url: str
    avatar: str
    description: str
    categorie: str


class DocDisplay(BaseModel):
    """Document model for API responses."""
    title: str
    url: str
    description: str
    categorie: str
