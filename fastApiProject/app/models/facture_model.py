
from pydantic import BaseModel, ConfigDict, Field


class LigneFacture(BaseModel):
    """Model for a single invoice line item."""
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
    """Request model for creating an invoice."""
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
    """Invoice model for API responses."""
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
