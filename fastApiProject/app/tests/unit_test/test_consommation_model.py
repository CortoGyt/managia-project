"""Tests unitaires du modèle du registre de consommation : conversion en micro-dollars et cohérence d'une ligne."""

from datetime import datetime, timezone

import pytest
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
    usd_vers_micros,
)
from pydantic import ValidationError


def ligne_finalisee(**surcharges):
    donnees = {
        "organism_id": "org-1",
        "user_email": "eleve@example.com",
        "type": TypeConsommation.TEXT,
        "modelused": "gpt-4o-mini",
        "statut": StatutConsommation.FINALISEE,
        "cout_statut": StatutCout.FOURNI,
        "cost_usd_micros": 320,
        "request_id": "req-1",
        "finalisee_at": datetime.now(timezone.utc),
    }
    donnees.update(surcharges)
    return donnees


class TestUsdVersMicros:

    def test_un_dollar_vaut_un_million_de_micros(self):
        assert usd_vers_micros(1.0) == 1_000_000

    def test_petit_cout_d_un_appel_texte(self):
        assert usd_vers_micros(0.00032) == 320

    def test_arrondi_au_plus_proche(self):
        assert usd_vers_micros(0.0000014) == 1
        assert usd_vers_micros(0.0000016) == 2

    def test_zero_reste_zero(self):
        assert usd_vers_micros(0) == 0

    def test_absence_de_montant_renvoie_none(self):
        assert usd_vers_micros(None) is None

    def test_montant_negatif_refuse(self):
        with pytest.raises(ValueError):
            usd_vers_micros(-0.01)

    def test_montant_non_fini_refuse(self):
        with pytest.raises(ValueError):
            usd_vers_micros(float("nan"))
        with pytest.raises(ValueError):
            usd_vers_micros(float("inf"))

    def test_texte_refuse(self):
        with pytest.raises(ValueError):
            usd_vers_micros("0.5")

    def test_les_sommes_restent_exactes(self):
        total = 0
        for _ in range(1000):
            total += usd_vers_micros(0.00032)
        assert total == 320_000


class TestLigneConsommation:

    def test_ligne_finalisee_valide(self):
        ligne = LigneConsommation(**ligne_finalisee())
        assert ligne.cost_usd_micros == 320

    def test_ligne_finalisee_sans_date_refusee(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(finalisee_at=None))

    def test_ligne_reservee_exige_un_cout_reserve(self):
        donnees = ligne_finalisee(
            type=TypeConsommation.VIDEO, statut=StatutConsommation.RESERVEE,
            cost_usd_micros=None, finalisee_at=None,
        )
        with pytest.raises(ValidationError):
            LigneConsommation(**donnees)
        donnees["reserved_usd_micros"] = 500_000
        assert LigneConsommation(**donnees).reserved_usd_micros == 500_000

    def test_ligne_reservee_n_a_pas_de_date_de_finalisation(self):
        donnees = ligne_finalisee(
            type=TypeConsommation.VIDEO, statut=StatutConsommation.RESERVEE,
            cost_usd_micros=None, reserved_usd_micros=500_000,
        )
        with pytest.raises(ValidationError):
            LigneConsommation(**donnees)

    def test_ligne_liberee_sans_cout(self):
        donnees = ligne_finalisee(
            type=TypeConsommation.VIDEO, statut=StatutConsommation.LIBEREE,
            cost_usd_micros=None, finalisee_at=None,
        )
        assert LigneConsommation(**donnees).statut == StatutConsommation.LIBEREE

    def test_ligne_liberee_avec_cout_refusee(self):
        donnees = ligne_finalisee(
            type=TypeConsommation.VIDEO, statut=StatutConsommation.LIBEREE,
            cost_usd_micros=100, finalisee_at=None,
        )
        with pytest.raises(ValidationError):
            LigneConsommation(**donnees)

    def test_cout_manquant_sans_montant(self):
        donnees = ligne_finalisee(cout_statut=StatutCout.MANQUANT, cost_usd_micros=None)
        assert LigneConsommation(**donnees).cost_usd_micros is None

    def test_cout_manquant_avec_montant_refuse(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(cout_statut=StatutCout.MANQUANT))

    def test_ligne_finalisee_sans_montant_et_sans_etre_manquante_refusee(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(cost_usd_micros=None))

    def test_montant_negatif_refuse(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(cost_usd_micros=-1))

    def test_organisme_vide_accepte_pour_un_superadmin_sans_organisme(self):
        ligne = LigneConsommation(**ligne_finalisee(organism_id=None))
        assert ligne.organism_id is None

    def test_organisme_chaine_vide_refuse(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(organism_id=""))

    def test_les_valeurs_d_enumeration_sont_stockees_en_chaines(self):
        donnees = LigneConsommation(**ligne_finalisee()).model_dump()
        assert donnees["type"] == "text"
        assert donnees["statut"] == "finalisee"
        assert type(donnees["statut"]) is str

    def test_champ_inconnu_refuse(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(prompt="contenu interdit dans le registre"))


class TestLigneLiberee:

    @staticmethod
    def ligne_liberee(**surcharges):
        donnees = {
            "organism_id": "org-1",
            "user_email": "eleve@example.com",
            "type": TypeConsommation.VIDEO,
            "modelused": "amazon-nova-reel-1-0",
            "statut": StatutConsommation.LIBEREE,
            "cout_statut": StatutCout.ESTIME,
            "reserved_usd_micros": 1_000_000,
            "request_id": "video:pub-1",
            "liberee_at": datetime.now(timezone.utc),
        }
        donnees.update(surcharges)
        return donnees

    def test_ligne_liberee_avec_date_de_liberation_acceptee(self):
        ligne = LigneConsommation(**self.ligne_liberee())
        assert ligne.statut == "liberee"
        assert ligne.liberee_at is not None

    def test_date_de_liberation_refusee_sur_une_ligne_finalisee(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**ligne_finalisee(liberee_at=datetime.now(timezone.utc)))

    def test_date_de_liberation_refusee_sur_une_ligne_reservee(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**self.ligne_liberee(statut=StatutConsommation.RESERVEE))

    def test_ligne_liberee_ne_porte_aucun_cout(self):
        with pytest.raises(ValidationError):
            LigneConsommation(**self.ligne_liberee(cost_usd_micros=500))
