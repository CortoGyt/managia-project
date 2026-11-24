"""Tests unitaires de BudgetService.situation_organisme : montants affichés à l'écran de budget."""

from datetime import datetime, timezone

import pytest
from app.models.reglages_model import ReglagesEffectifs
from app.services import budget_service as module_budget
from app.services.base import ServiceBase
from app.services.budget_service import BudgetService

EUR = 1_000_000


class RegistreFactice:
    def __init__(self):
        self.totaux = {"finalise_micros": 0, "reserve_micros": 0, "lignes_sans_cout": 0}
        self.demandes = []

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
def reglages():
    return ReglagesFactices()


@pytest.fixture
def service(monkeypatch, registre, reglages):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr(module_budget, "ConsommationCRUD", lambda: registre)
    monkeypatch.setattr(module_budget, "ReglagesService", lambda: reglages)
    return BudgetService()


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

    def test_taux_et_marge_s_appliquent(self, service, registre, reglages):
        reglages.valeurs = reglages.valeurs.model_copy(
            update={"taux_usd_eur_micros": 900_000, "marge_bp": 2_000}
        )
        registre.totaux = {
            "finalise_micros": 10 * EUR,
            "reserve_micros": 0,
            "lignes_sans_cout": 0,
        }
        situation = service.situation_organisme("org-1")
        assert situation["consomme_centimes"] == 1_080  # 10 x 0,90 x 1,20 = 10,80 EUR
        assert situation["marge_bp"] == 2_000
        assert situation["taux_usd_eur_micros"] == 900_000

    def test_sous_le_plafond(self, service, registre):
        registre.totaux = {
            "finalise_micros": 5 * EUR,
            "reserve_micros": 0,
            "lignes_sans_cout": 0,
        }
        situation = service.situation_organisme("org-1")
        assert situation["depasse"] is False
        assert situation["en_alerte"] is False

    def test_alerte_a_95_pour_cent(self, service, registre):
        registre.totaux = {
            "finalise_micros": 19 * EUR,
            "reserve_micros": 0,
            "lignes_sans_cout": 0,
        }
        situation = service.situation_organisme("org-1")
        assert situation["en_alerte"] is True
        assert situation["depasse"] is False

    def test_plafond_atteint_est_depasse(self, service, registre):
        registre.totaux = {
            "finalise_micros": 15 * EUR,
            "reserve_micros": 5 * EUR,
            "lignes_sans_cout": 0,
        }
        situation = service.situation_organisme("org-1")
        assert situation["depasse"] is True
        assert situation["engage_centimes"] == 2_000

    def test_plafond_a_zero_est_toujours_depasse(self, service, reglages):
        reglages.valeurs = reglages.valeurs.model_copy(
            update={"plafond_organisme_centimes": 0}
        )
        assert service.situation_organisme("org-1")["depasse"] is True

    def test_mois_et_periode(self, service, registre):
        situation = service.situation_organisme(
            "org-1", maintenant=datetime(2026, 12, 25, 23, 59, tzinfo=timezone.utc)
        )
        assert situation["mois"] == "2026-12"
        organism_id, debut, fin = registre.demandes[0]
        assert organism_id == "org-1"
        assert debut == datetime(2026, 12, 1, tzinfo=timezone.utc)
        assert fin == datetime(2027, 1, 1, tzinfo=timezone.utc)
