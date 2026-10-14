"""Réglages de consommation : taux de change, marge et plafonds.

Deux niveaux :
- les réglages globaux (un seul document, valeurs par défaut du code tant qu'il n'existe pas) ;
- les surcharges par organisme, facultatives : un champ absent hérite de la valeur globale.

Unités (voir utils/monnaie_utils.py) : taux en micro-euros par dollar, marge en points de base, plafonds en
centimes d'euro. Le plafond s'applique au prix facturé (coût converti en euros, marge comprise).
"""

from pydantic import BaseModel, ConfigDict, Field

TAUX_USD_EUR_MICROS_DEFAUT = 900_000  # valeur de départ à ajuster : 0,90 EUR pour 1 USD
MARGE_BP_DEFAUT = 0
PLAFOND_ORGANISME_CENTIMES_DEFAUT = 2_000  # 20 EUR
PLAFOND_UTILISATEUR_CENTIMES_DEFAUT = 2_000  # 20 EUR

TAUX_MIN, TAUX_MAX = 1, 10_000_000
MARGE_MIN_BP, MARGE_MAX_BP = 0, 100_000
PLAFOND_MIN_CENTIMES, PLAFOND_MAX_CENTIMES = 0, 100_000_000

ID_DOCUMENT_GLOBAL = "global"


def id_document_organisme(organism_id: str) -> str:
    return f"organisme:{organism_id}"


class ReglagesGlobaux(BaseModel):
    """Réglages globaux complets, tels que lus par le reste de l'application."""
    model_config = ConfigDict(extra="forbid")

    taux_usd_eur_micros: int = Field(default=TAUX_USD_EUR_MICROS_DEFAUT, ge=TAUX_MIN, le=TAUX_MAX)
    marge_bp: int = Field(default=MARGE_BP_DEFAUT, ge=MARGE_MIN_BP, le=MARGE_MAX_BP)
    plafond_organisme_centimes: int = Field(
        default=PLAFOND_ORGANISME_CENTIMES_DEFAUT, ge=PLAFOND_MIN_CENTIMES, le=PLAFOND_MAX_CENTIMES
    )
    plafond_utilisateur_centimes: int = Field(
        default=PLAFOND_UTILISATEUR_CENTIMES_DEFAUT, ge=PLAFOND_MIN_CENTIMES, le=PLAFOND_MAX_CENTIMES
    )


class ReglagesGlobauxUpdate(BaseModel):
    """Modification partielle des réglages globaux : seuls les champs envoyés changent."""
    model_config = ConfigDict(extra="forbid")

    taux_usd_eur_micros: int | None = Field(default=None, ge=TAUX_MIN, le=TAUX_MAX)
    marge_bp: int | None = Field(default=None, ge=MARGE_MIN_BP, le=MARGE_MAX_BP)
    plafond_organisme_centimes: int | None = Field(
        default=None, ge=PLAFOND_MIN_CENTIMES, le=PLAFOND_MAX_CENTIMES
    )
    plafond_utilisateur_centimes: int | None = Field(
        default=None, ge=PLAFOND_MIN_CENTIMES, le=PLAFOND_MAX_CENTIMES
    )


class ReglagesOrganismeUpdate(BaseModel):
    """Modification partielle des surcharges d'un organisme.

    Un champ envoyé avec une valeur la définit ; un champ envoyé à null supprime la surcharge (retour à la
    valeur globale) ; un champ non envoyé ne change pas. Le taux de change reste global.
    """
    model_config = ConfigDict(extra="forbid")

    marge_bp: int | None = Field(default=None, ge=MARGE_MIN_BP, le=MARGE_MAX_BP)
    plafond_organisme_centimes: int | None = Field(
        default=None, ge=PLAFOND_MIN_CENTIMES, le=PLAFOND_MAX_CENTIMES
    )
    plafond_utilisateur_centimes: int | None = Field(
        default=None, ge=PLAFOND_MIN_CENTIMES, le=PLAFOND_MAX_CENTIMES
    )


class ReglagesEffectifs(BaseModel):
    """Valeurs réellement appliquées à un organisme (surcharge sinon valeur globale)."""
    model_config = ConfigDict(extra="forbid")

    taux_usd_eur_micros: int
    marge_bp: int
    plafond_organisme_centimes: int
    plafond_utilisateur_centimes: int
