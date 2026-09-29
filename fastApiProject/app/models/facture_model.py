
from pydantic import BaseModel, ConfigDict, Field


class LigneFacture(BaseModel):
    """Modèle pour une ligne de facture."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "description": "Formation Python",
                "quantite": 1.0,
                "prix": 500.0
            }
        }
    )
    description: str
    quantite: float = Field(gt=0)
    prix: float = Field(gt=0)


class FactureCreate(BaseModel):
    """Modèle de requête pour créer une facture."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "client_slug": "mon-client",
                "lignes": [
                    {
                        "description": "Formation Python",
                        "quantite": 1.0,
                        "prix": 500.0
                    }
                ]
            }
        }
    )
    client_slug: str
    lignes: list[LigneFacture]


class FactureDisplay(BaseModel):
    """Modèle de facture pour les réponses de l'API."""
    model_config = ConfigDict(populate_by_name=True)
    numero: str
    emetteur_id: str
    client_id: str
    lignes: list[LigneFacture]
    total_ht: float
    tva: float
    total_ttc: float
    created_at: str
    id: str | None = Field(default=None, alias="_id")
