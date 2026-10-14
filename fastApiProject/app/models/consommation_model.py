"""Modèle du registre de consommation.

Le registre garde une ligne par appel à un modèle facturé par le fournisseur (EdenAI). Il ne contient aucun
contenu (ni prompt ni réponse) : seulement de quoi imputer et compter l'argent.

Règles du registre :
- on n'efface jamais une ligne et on ne modifie jamais son coût une fois finalisé ;
- seule exception, la ligne d'une vidéo : réservée au lancement, puis finalisée (coût réel) ou libérée (échec) ;
- le coût est un entier en micro-dollars (1 USD = 1 000 000), arrondi une seule fois à l'écriture, pour que
  les sommes soient exactes. La conversion en euros et l'arrondi en centimes se font à la facturation.
"""

import math
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

MICROS_PAR_USD = 1_000_000

# Montant réservé pour une vidéo quand le fournisseur n'annonce aucun coût à la soumission (1 USD).
# Le coût réel remplace cette estimation quand la vidéo est terminée.
RESERVATION_VIDEO_DEFAUT_USD_MICROS = 1_000_000


class TypeConsommation(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    COMPARISON = "comparison"  # une ligne par modèle comparé, reliées par comparison_id


class StatutConsommation(str, Enum):
    RESERVEE = "reservee"    # vidéo en cours : le coût estimé compte déjà dans le plafond
    FINALISEE = "finalisee"  # coût définitif
    LIBEREE = "liberee"      # vidéo en échec : rien à facturer


class StatutCout(str, Enum):
    FOURNI = "fourni"        # coût renvoyé par le fournisseur
    MANQUANT = "manquant"    # le fournisseur n'a pas renvoyé de coût : à contrôler
    ESTIME = "estime"        # coût estimé par nos soins


def usd_vers_micros(montant_usd: float | None) -> int | None:
    """Convertit un montant en dollars en micro-dollars entiers (arrondi au plus proche).

    Renvoie None si le montant est absent. Refuse un montant négatif ou non fini.
    """
    if montant_usd is None:
        return None
    if isinstance(montant_usd, bool) or not isinstance(montant_usd, int | float):
        raise ValueError("Le montant doit être un nombre")
    if not math.isfinite(montant_usd) or montant_usd < 0:
        raise ValueError("Le montant doit être un nombre positif ou nul")
    return round(montant_usd * MICROS_PAR_USD)


class LigneConsommation(BaseModel):
    """Une ligne du registre, telle qu'elle est écrite en base."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    # Vide pour un SuperAdmin sans organisme : la ligne est écrite mais n'est comptée dans aucun organisme.
    organism_id: str | None = Field(..., min_length=1)
    user_email: str = Field(..., min_length=1)
    type: TypeConsommation
    modelused: str = Field(..., min_length=1)
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)

    statut: StatutConsommation
    cout_statut: StatutCout
    cost_usd_micros: int | None = Field(default=None, ge=0)
    reserved_usd_micros: int | None = Field(default=None, ge=0)

    # Clé d'idempotence : une seconde écriture avec la même clé ne crée pas de doublon.
    request_id: str = Field(..., min_length=1)
    comparison_id: str | None = None

    # Pointeur vers le document de contenu (prompt, image, vidéo). Il peut devenir orphelin si l'utilisateur
    # supprime ce contenu : le registre, lui, reste.
    ref_collection: str | None = None
    ref_id: str | None = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finalisee_at: datetime | None = None
    liberee_at: datetime | None = None

    @model_validator(mode="after")
    def verifier_coherence(self):
        if self.statut == StatutConsommation.FINALISEE and self.finalisee_at is None:
            raise ValueError("Une ligne finalisée doit avoir une date de finalisation")
        if self.statut != StatutConsommation.FINALISEE and self.finalisee_at is not None:
            raise ValueError("Seule une ligne finalisée a une date de finalisation")
        if self.statut != StatutConsommation.LIBEREE and self.liberee_at is not None:
            raise ValueError("Seule une ligne libérée a une date de libération")
        if self.statut == StatutConsommation.RESERVEE and self.reserved_usd_micros is None:
            raise ValueError("Une ligne réservée doit porter le coût estimé réservé")
        if self.statut == StatutConsommation.LIBEREE and self.cost_usd_micros:
            raise ValueError("Une ligne libérée ne porte aucun coût")
        if self.cout_statut == StatutCout.MANQUANT and self.cost_usd_micros is not None:
            raise ValueError("Un coût manquant ne peut pas avoir de montant")
        if self.cout_statut != StatutCout.MANQUANT and self.statut == StatutConsommation.FINALISEE \
                and self.cost_usd_micros is None:
            raise ValueError("Une ligne finalisée dont le coût n'est pas manquant doit avoir un montant")
        return self
