"""Tests unitaires de BudgetService : état du budget (plafonds, alerte, reste), période du mois et montants de la
situation d'un organisme.

Le registre et les réglages sont remplacés par des faux, aucune base n'est utilisée.
"""

from datetime import datetime, timezone

import pytest
from app.models.reglages_model import ReglagesEffectifs
from app.services import budget_service as module_budget
from app.services.base import ServiceBase
from app.services.budget_service import BudgetService, EtatBudget

EUR = 1_000_000  # un euro en micro-euros


class RegistreFactice:
    def __init__(self):
        self.par_organisme = {}
        self.par_utilisateur = {}
        self.periodes = []
        self.totaux = {"finalise_micros": 0, "reserve_micros": 0, "lignes_sans_cout": 0}
        self.demandes = []

    def engage_micros_organisme(self, organism_id, debut, fin):
        self.periodes.append((debut, fin))
        return self.par_organisme.get(organism_id, 0)

    def engage_micros_utilisateur(self, user_email, debut, fin):
        self.periodes.append((debut, fin))
        return self.par_utilisateur.get(user_email, 0)

    def totaux_organisme(self, organism_id, debut, fin):
        self.demandes.append((organism_id, debut, fin))
        return self.totaux


class ReglagesFactices:
    def __init__(self):
        self.valeurs = ReglagesEffectifs(
            taux_usd_eur_micros=1_000_000,
            marge_bp=0,
            plafond_organisme_centimes=2_000,
            plafond_utilisateur_centimes=500,
        )

    def obtenir_effectifs(self, organism_id):
        return self.valeurs


@pytest.fixture
def registre():
    return RegistreFactice()


@pytest.fixture
def service(monkeypatch, registre):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr(module_budget, "ConsommationCRUD", lambda: registre)
    monkeypatch.setattr(module_budget, "ReglagesService", ReglagesFactices)
    return BudgetService()


class TestEtatBudget:

    def test_organisme_exactement_au_plafond_est_bloque(self):
        etat = EtatBudget(1 * EUR, 20 * EUR, 20 * EUR, 20 * EUR)
        assert etat.organisme_depasse is True

    def test_alerte_a_95_pour_cent_de_l_organisme(self):
        etat = EtatBudget(1 * EUR, 20 * EUR, 19 * EUR, 20 * EUR)
        assert etat.organisme_depasse is False
        assert etat.en_alerte is True
        assert etat.restant_micros == 1 * EUR

    def test_juste_sous_le_seuil_pas_d_alerte(self):
        etat = EtatBudget(1 * EUR, 20 * EUR, 18_999_999, 20 * EUR)
        assert etat.en_alerte is False

    def test_utilisateur_au_dessus_de_son_plafond_n_est_jamais_bloque(self):
        etat = EtatBudget(25 * EUR, 20 * EUR, 25 * EUR, 1000 * EUR)
        assert etat.organisme_depasse is False
        assert etat.en_alerte is True
        assert etat.restant_micros == 0

    def test_le_reste_est_le_plus_petit_des_deux(self):
        etat = EtatBudget(18 * EUR, 20 * EUR, 19_500_000, 20 * EUR)
        assert etat.restant_micros == 500_000

    def test_sans_organisme_seul_le_plafond_utilisateur_compte(self):
        etat = EtatBudget(19 * EUR, 20 * EUR)
        assert etat.organisme_depasse is False
        assert etat.en_alerte is True
        assert etat.restant_micros == 1 * EUR


class TestEvaluer:

    def test_periode_est_le_mois_calendaire_utc(self, service, registre):
        service.evaluer("a@example.com", "org-1", maintenant=datetime(2026, 12, 25, 23, 59, tzinfo=timezone.utc))
        debut, fin = registre.periodes[0]
        assert debut == datetime(2026, 12, 1, tzinfo=timezone.utc)
        assert fin == datetime(2027, 1, 1, tzinfo=timezone.utc)


class TestSituationOrganisme:

    def test_montants_en_centimes(self, service, registre):
        registre.totaux = {
            "finalise_micros": 3_500_000,
            "reserve_micros": 1_250_000,
            "lignes_sans_cout": 2,
        }
        situation = service.situation_organisme("org-1")
        assert situation["consomme_centimes"] == 350
        assert situation["reserve_centimes"] == 125
        assert situation["engage_centimes"] == 475
        assert situation["plafond_centimes"] == 2_000
        assert situation["plafond_utilisateur_centimes"] == 500
        assert situation["lignes_sans_cout"] == 2

    def test_alerte_a_95_pour_cent(self, service, registre):
        registre.totaux = {
            "finalise_micros": 19 * EUR,
            "reserve_micros": 0,
            "lignes_sans_cout": 0,
        }
        situation = service.situation_organisme("org-1")
        assert situation["en_alerte"] is True
        assert situation["depasse"] is False

    def test_mois_et_periode(self, service, registre):
        situation = service.situation_organisme(
            "org-1", maintenant=datetime(2026, 12, 25, 23, 59, tzinfo=timezone.utc)
        )
        assert situation["mois"] == "2026-12"
        organism_id, debut, fin = registre.demandes[0]
        assert organism_id == "org-1"
        assert debut == datetime(2026, 12, 1, tzinfo=timezone.utc)
        assert fin == datetime(2027, 1, 1, tzinfo=timezone.utc)
