from datetime import datetime

from pydantic import BaseModel, Field


class UsageStats(BaseModel):
    id: str = Field(..., description="ID de document MongoDB")
    type: str = Field(..., description="Type de requête IA : 'text', 'image' ou 'video'")
    modelused: str = Field(..., description="Identifiant du modèle utilisé")
    prompt: str = Field(..., description="Texte du prompt de l'utilisateur")
    tokens_in: int = Field(0, description="Nombre de tokens d'entrée consommés")
    tokens_out: int = Field(0, description="Nombre de tokens de sortie générés")
    total_tokens: int = Field(0, description="Total des tokens consommés")
    cost: float = Field(..., description="Coût de la requête en USD")
    created_at: datetime = Field(..., description="Horodatage de la requête")


class UserGlobalUsage(BaseModel):
    total_cost: float = Field(..., description="Coût total de toutes les requêtes en USD")
    total_requests: int = Field(..., description="Nombre total de requêtes IA effectuées")
    details: list[UsageStats] = Field(..., description="Répartition par requête")
