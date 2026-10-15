from datetime import datetime

from pydantic import BaseModel, Field


class UsageStats(BaseModel):
    id: str = Field(..., description="ID de document MongoDB")
    type: str = Field(..., description="Type d'affichage : 'text', 'image' ou 'video' (une comparaison compte comme du texte)")
    source: str = Field("", description="Type du registre : 'text', 'image', 'video' ou 'comparison'")
    user_email: str = Field("", description="Utilisateur qui a fait la requête")
    modelused: str = Field(..., description="Identifiant du modèle utilisé")
    detail: str = Field("", description="Libellé de la ligne : le registre ne garde pas le contenu des requêtes")
    statut: str = Field("", description="Statut de la ligne du registre : reservee, finalisee ou liberee")
    tokens_in: int = Field(0, description="Nombre de tokens d'entrée consommés")
    tokens_out: int = Field(0, description="Nombre de tokens de sortie générés")
    total_tokens: int = Field(0, description="Total des tokens consommés")
    cost: float = Field(..., description="Prix facturé de la requête en euros (taux et marge de l'organisme compris)")
    created_at: datetime = Field(..., description="Horodatage de la requête")


class UserGlobalUsage(BaseModel):
    total_cost: float = Field(..., description="Prix facturé total en euros")
    total_requests: int = Field(..., description="Nombre total de requêtes IA effectuées")
    details: list[UsageStats] = Field(..., description="Répartition par requête")
