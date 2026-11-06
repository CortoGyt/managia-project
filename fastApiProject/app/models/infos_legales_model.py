"""Informations légales d'un organisme, nécessaires pour émettre des factures.

Tous les champs sont optionnels et sans valeur par défaut, volontairement :
cette classe sert aussi de base à OrganismeUpdate, où un défaut (par exemple
pays="FR") écraserait la valeur en base à chaque modification. Les valeurs par
défaut s'appliquent à la création, dans le CRUD.

Un champ vide ("" ou espaces) est traité comme absent, pour les formulaires.
"""

import re

from app.utils.facture.iban_utils import iban_valide, normaliser_iban
from app.utils.facture.siren_siret_utils import siren_valide, siret_valide
from pydantic import BaseModel, Field, field_validator, model_validator

CHAMPS_INFOS_LEGALES = [
    "siren",
    "siret",
    "tva_intracom",
    "forme_juridique",
    "capital_social_cents",
    "ville_rcs",
    "pays",
    "iban",
    "bic",
    "numero_declaration_activite",
    "conditions_paiement_defaut",
    "taux_penalites_retard_bp_defaut",
]

PATTERN_TVA_INTRACOM = re.compile(r"^[A-Z]{2}[A-Z0-9]{2,12}$")
PATTERN_BIC = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def _sans_espaces(valeur):
    """Retire tous les espaces d'une chaîne ; une chaîne vide devient None."""
    if valeur is None:
        return None
    if not isinstance(valeur, str):
        return valeur
    resultat = "".join(valeur.split())
    if resultat == "":
        return None
    return resultat


def _texte_nettoye(valeur):
    """Retire les espaces en début et fin ; une chaîne vide devient None."""
    if valeur is None:
        return None
    if not isinstance(valeur, str):
        return valeur
    resultat = valeur.strip()
    if resultat == "":
        return None
    return resultat


class InfosLegalesOrganisme(BaseModel):
    siren: str | None = Field(default=None, description="9 chiffres, clé de Luhn vérifiée")
    siret: str | None = Field(default=None, description="14 chiffres, commence par le SIREN")
    tva_intracom: str | None = Field(default=None, description="Ex. FR00552032534")
    forme_juridique: str | None = Field(default=None, max_length=100)
    capital_social_cents: int | None = Field(default=None, ge=0)
    ville_rcs: str | None = Field(default=None, max_length=100)
    pays: str | None = Field(default=None, description="Code ISO à 2 lettres, défaut FR à la création")
    iban: str | None = None
    bic: str | None = None
    numero_declaration_activite: str | None = Field(default=None, max_length=30)
    conditions_paiement_defaut: str | None = Field(default=None, max_length=500)
    taux_penalites_retard_bp_defaut: int | None = Field(default=None, ge=0, le=10000)

    # ---------- normalisation et validation champ par champ ----------

    @field_validator("siren", mode="before")
    @classmethod
    def valider_siren(cls, valeur):
        valeur = _sans_espaces(valeur)
        if valeur is None:
            return None
        if not siren_valide(valeur):
            raise ValueError("SIREN invalide : 9 chiffres avec une clé de contrôle correcte")
        return valeur

    @field_validator("siret", mode="before")
    @classmethod
    def valider_siret(cls, valeur):
        valeur = _sans_espaces(valeur)
        if valeur is None:
            return None
        if not siret_valide(valeur):
            raise ValueError("SIRET invalide : 14 chiffres avec une clé de contrôle correcte")
        return valeur

    @field_validator("tva_intracom", mode="before")
    @classmethod
    def valider_tva_intracom(cls, valeur):
        valeur = _sans_espaces(valeur)
        if valeur is None:
            return None
        if not isinstance(valeur, str):
            raise ValueError("Numéro de TVA intracommunautaire invalide")
        valeur = valeur.upper()
        if not PATTERN_TVA_INTRACOM.match(valeur):
            raise ValueError("Numéro de TVA intracommunautaire invalide (ex. FR00552032534)")
        return valeur

    @field_validator("iban", mode="before")
    @classmethod
    def valider_iban(cls, valeur):
        valeur = _sans_espaces(valeur)
        if valeur is None:
            return None
        if not iban_valide(valeur):
            raise ValueError("IBAN invalide")
        return normaliser_iban(valeur)

    @field_validator("bic", mode="before")
    @classmethod
    def valider_bic(cls, valeur):
        valeur = _sans_espaces(valeur)
        if valeur is None:
            return None
        if not isinstance(valeur, str):
            raise ValueError("BIC invalide")
        valeur = valeur.upper()
        if not PATTERN_BIC.match(valeur):
            raise ValueError("BIC invalide (8 ou 11 caractères)")
        return valeur

    @field_validator("pays", mode="before")
    @classmethod
    def valider_pays(cls, valeur):
        valeur = _sans_espaces(valeur)
        if valeur is None:
            return None
        if not isinstance(valeur, str):
            raise ValueError("Code pays invalide")
        valeur = valeur.upper()
        if len(valeur) != 2 or not valeur.isalpha() or not valeur.isascii():
            raise ValueError("Le pays doit être un code ISO à 2 lettres (ex. FR)")
        return valeur

    @field_validator(
        "forme_juridique",
        "ville_rcs",
        "numero_declaration_activite",
        "conditions_paiement_defaut",
        mode="before",
    )
    @classmethod
    def nettoyer_textes(cls, valeur):
        return _texte_nettoye(valeur)

    # ---------- cohérence entre champs ----------

    @model_validator(mode="after")
    def verifier_coherence(self):
        if self.siren and self.siret and not self.siret.startswith(self.siren):
            raise ValueError("Le SIRET doit commencer par le SIREN")

        # Un numéro de TVA français est : FR + clé à 2 caractères + SIREN
        if (
            self.siren
            and self.tva_intracom
            and self.tva_intracom.startswith("FR")
            and len(self.tva_intracom) == 13
            and self.tva_intracom[4:] != self.siren
        ):
            raise ValueError("Le numéro de TVA français doit se terminer par le SIREN")
        return self
