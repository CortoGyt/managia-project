"""Facturation mensuelle de la consommation : demandes de l'API et constantes.

Le système ne fait que créer des brouillons de facture. Aucune facture n'est jamais émise automatiquement :
l'émission reste un geste volontaire, sur chaque brouillon, par POST /factures/{id}/emettre.
"""

from app.models.facture_model import OBJECT_ID_PATTERN
from pydantic import BaseModel, ConfigDict, Field

# Document des réglages (collection reglages_db) qui porte l'organisme émetteur des factures de consommation
ID_DOCUMENT_FACTURATION = "facturation"

# La consommation est facturée avec 20 % de TVA : le prix du registre (coût x taux x (1 + marge)) est le montant HT.
# Le taux reste modifiable sur le brouillon avant émission.
TAUX_TVA_CONSOMMATION_BP = 2000

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


class GenererBrouillonsConsommation(BaseModel):
    """Demande de génération des brouillons pour un mois terminé (AAAA-MM, mois calendaire UTC)."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"periode": "2026-10"}})

    periode: str = Field(pattern=PERIODE_PATTERN)


class ReglageFacturationUpdate(BaseModel):
    """Organisme qui émet les factures de consommation (l'organisme « plateforme »)."""

    model_config = ConfigDict(extra="forbid")

    emetteur_id: str = Field(pattern=OBJECT_ID_PATTERN)
