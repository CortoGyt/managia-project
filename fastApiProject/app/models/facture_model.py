from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional
from datetime import datetime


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
    """Modèle pour la création d'une facture."""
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
    lignes: List[LigneFacture]


class FactureDisplay(BaseModel):
    """Modèle pour l'affichage d'une facture."""
    model_config = ConfigDict(populate_by_name=True)
    numero: str
    emetteur_id: str
    client_id: str
    lignes: List[LigneFacture]
    total_ht: float
    tva: float
    total_ttc: float
    created_at: str
    id: Optional[str] = Field(default=None, alias="_id")
