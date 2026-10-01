"""Modèles du système de facture.

Sur le fil (requêtes et réponses), tout est entier :
- montants en centimes (suffixe _cents) : 1250 = 12,50 EUR ;
- quantités en centièmes (suffixe _centiemes) : 50 = 0,5 ;
- taux en points de base (suffixe _bp) : 2000 = 20 %.
Les totaux ne sont jamais acceptés en entrée : ils sont toujours calculés côté serveur.
"""

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

OBJECT_ID_PATTERN = r"^[0-9a-fA-F]{24}$"

# Taux de TVA acceptés (France métropolitaine). À étendre ici si besoin (DOM, etc.).
TAUX_TVA_AUTORISES_BP = (0, 210, 550, 1000, 2000)

MAX_LIGNES = 50
MAX_PRIX_CENTS = 100_000_000_000   # 1 milliard d'euros
MAX_QUANTITE_CENTIEMES = 10_000_000  # 100 000 unités
INDEMNITE_RECOUVREMENT_DEFAUT_CENTS = 4000  # 40 EUR, indemnité forfaitaire légale
MAX_INDEMNITE_CENTS = 100_000


class TypeDocument(str, Enum):
    FACTURE = "facture"
    AVOIR = "avoir"


class StatutFacture(str, Enum):
    BROUILLON = "brouillon"
    EMISE = "emise"
    PAYEE = "payee"
    ANNULEE = "annulee"


class CategorieOperation(str, Enum):
    LIVRAISON_BIENS = "livraison_biens"
    PRESTATION_SERVICES = "prestation_services"
    MIXTE = "mixte"


# Transitions de statut autorisées. Toute autre transition est refusée par le service.
TRANSITIONS_STATUT = {
    StatutFacture.BROUILLON: (StatutFacture.EMISE,),
    StatutFacture.EMISE: (StatutFacture.PAYEE, StatutFacture.ANNULEE),
    StatutFacture.PAYEE: (),
    StatutFacture.ANNULEE: (),
}


# ---------------------------------------------------------------------------
# Lignes
# ---------------------------------------------------------------------------

class LigneFactureCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "description": "Formation Python",
                "quantite_centiemes": 100,
                "prix_unitaire_ht_cents": 50000,
                "taux_tva_bp": 2000,
            }
        },
    )

    description: str = Field(min_length=1, max_length=200)
    quantite_centiemes: int = Field(gt=0, le=MAX_QUANTITE_CENTIEMES, description="100 = 1 unité, 50 = 0,5")
    prix_unitaire_ht_cents: int = Field(ge=0, le=MAX_PRIX_CENTS, description="1250 = 12,50 EUR")
    taux_tva_bp: int = Field(description="0, 210, 550, 1000 ou 2000 (2000 = 20 %)")

    @field_validator("description", mode="before")
    @classmethod
    def nettoyer_description(cls, valeur):
        if isinstance(valeur, str):
            return valeur.strip()
        return valeur

    @field_validator("taux_tva_bp")
    @classmethod
    def verifier_taux(cls, valeur):
        if valeur not in TAUX_TVA_AUTORISES_BP:
            raise ValueError(f"Taux de TVA non autorisé, valeurs possibles : {list(TAUX_TVA_AUTORISES_BP)}")
        return valeur


class LigneFactureDisplay(BaseModel):
    description: str
    quantite_centiemes: int
    prix_unitaire_ht_cents: int
    taux_tva_bp: int
    total_ht_cents: int


# ---------------------------------------------------------------------------
# Création et modification d'un brouillon
# ---------------------------------------------------------------------------

class FactureInfosCommunes(BaseModel):
    """Champs communs à la création et à la modification, tous optionnels.

    Les valeurs par défaut (catégorie, indemnité, conditions de paiement, pénalités)
    sont appliquées par le service à la création, à partir des défauts de l'organisme.
    """

    model_config = ConfigDict(extra="forbid")

    date_prestation: date | None = None
    date_echeance: date | None = None
    categorie_operation: CategorieOperation | None = None
    adresse_livraison: str | None = Field(default=None, max_length=300)
    conditions_paiement: str | None = Field(default=None, max_length=500)
    taux_penalites_retard_bp: int | None = Field(default=None, ge=0, le=10000)
    indemnite_recouvrement_cents: int | None = Field(default=None, ge=0, le=MAX_INDEMNITE_CENTS)
    mention_tva: str | None = Field(default=None, max_length=300)
    tva_sur_les_debits: bool | None = None


class FactureCreate(FactureInfosCommunes):
    """Création d'un brouillon."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "client_id": "64b7f0c2a1b2c3d4e5f60718",
                "lignes": [
                    {
                        "description": "Formation Python",
                        "quantite_centiemes": 100,
                        "prix_unitaire_ht_cents": 50000,
                        "taux_tva_bp": 2000,
                    }
                ],
            }
        },
    )

    client_id: str = Field(pattern=OBJECT_ID_PATTERN)
    emetteur_id: str | None = Field(
        default=None,
        pattern=OBJECT_ID_PATTERN,
        description="Réservé au SuperAdmin. Pour un Admin, l'émetteur est toujours son organisme.",
    )
    lignes: list[LigneFactureCreate] = Field(min_length=1, max_length=MAX_LIGNES)


class FactureUpdate(FactureInfosCommunes):
    """Modification d'un brouillon. Si lignes est fourni, il remplace toutes les lignes."""

    client_id: str | None = Field(default=None, pattern=OBJECT_ID_PATTERN)
    lignes: list[LigneFactureCreate] | None = Field(default=None, min_length=1, max_length=MAX_LIGNES)

    @model_validator(mode="after")
    def verifier_au_moins_un_champ(self):
        if not self.model_fields_set:
            raise ValueError("Aucune modification fournie")
        return self


# ---------------------------------------------------------------------------
# Affichage
# ---------------------------------------------------------------------------

class SnapshotOrganisme(BaseModel):
    """Copie figée d'un organisme au moment de l'émission.

    Liste blanche de champs : on ne copie ni admin_ids ni aucune donnée interne.
    Le snapshot du client ne contient ni IBAN ni BIC.
    """

    model_config = ConfigDict(extra="forbid")

    organism_id: str
    nom: str
    adresse: str
    code_postal: str
    ville: str
    contact: str
    org_code: str | None = None
    siren: str | None = None
    siret: str | None = None
    tva_intracom: str | None = None
    forme_juridique: str | None = None
    capital_social_cents: int | None = None
    ville_rcs: str | None = None
    pays: str | None = None
    iban: str | None = None
    bic: str | None = None
    numero_declaration_activite: str | None = None


class DetailTva(BaseModel):
    taux_bp: int
    base_ht_cents: int
    montant_tva_cents: int


class FactureDisplay(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    type: TypeDocument
    statut: StatutFacture
    numero: str | None = None
    facture_origine_id: str | None = None

    # Brouillon : références vivantes. Émise : snapshots figés.
    emetteur_id: str | None = None
    client_id: str | None = None
    emetteur: SnapshotOrganisme | None = None
    client: SnapshotOrganisme | None = None

    lignes: list[LigneFactureDisplay]
    total_ht_cents: int
    detail_tva: list[DetailTva]
    total_tva_cents: int
    total_ttc_cents: int

    date_emission: date | None = None
    date_prestation: date | None = None
    date_echeance: date | None = None
    categorie_operation: CategorieOperation | None = None
    adresse_livraison: str | None = None
    conditions_paiement: str | None = None
    taux_penalites_retard_bp: int | None = None
    indemnite_recouvrement_cents: int | None = None
    mention_tva: str | None = None
    tva_sur_les_debits: bool | None = None

    created_at: datetime
    emise_at: datetime | None = None
    payee_at: datetime | None = None
