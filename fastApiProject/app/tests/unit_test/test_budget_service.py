"""Tests unitaires du budget calculé sur le registre : état, plafonds, période et dépendance check_budget.

Le CRUD du registre et le service des réglages sont remplacés par des faux, aucune base n'est utilisée.
"""

from datetime import datetime, timezone

import pytest
from app.models.reglages_model import ReglagesEffectifs
from app.services import budget_service as module_budget
from app.services.base import ServiceBase
from app.services.budget_service import BudgetService, EtatBudget
from fastapi import HTTPException, Response

EUR = 1_000_000  # un euro en micro-euros


class RegistreFactice:
    def __init__(self):
        self.par_organisme = {}
        self.par_utilisateur = {}
        self.periodes = []

    def engage_micros_organisme(self, organism_id, debut, fin):
        self.periodes.append((debut, fin))
        return self.par_organisme.get(organism_id, 0)

    def engage_micros_utilisateur(self, user_email, debut, fin):
        self.periodes.append((debut, fin))
        return self.par_utilisateur.get(user_email, 0)


class ReglagesFactices:
    def __init__(self):
        self.valeurs = ReglagesEffectifs(
            taux_usd_eur_micros=1_000_000,
            marge_bp=0,
            plafond_organisme_centimes=2_000,
            plafond_utilisateur_centimes=2_000,
        )
        self.organismes_demandes = []

    def get_effectifs(self, organism_id):
        self.organismes_demandes.append(organism_id)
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


class TestEtatBudget:

    def test_organisme_sous_le_plafond(self):
        etat = EtatBudget(1 * EUR, 20 * EUR, 5 * EUR, 20 * EUR)
        assert etat.organisme_depasse is False
        assert etat.en_alerte is False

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

    def test_plafond_organisme_a_zero_bloque_tout(self):
        etat = EtatBudget(0, 20 * EUR, 0, 0)
        assert etat.organisme_depasse is True


class TestEvaluer:

    def test_convertit_le_cout_en_euros_avec_taux_et_marge(self, service, registre, reglages):
        reglages.valeurs = reglages.valeurs.model_copy(update={"taux_usd_eur_micros": 900_000, "marge_bp": 2_000})
        registre.par_organisme["org-1"] = 10 * EUR  # 10 USD
        registre.par_utilisateur["a@example.com"] = 5 * EUR
        etat = service.evaluer("a@example.com", "org-1")
        assert etat.prix_organisme_micros == 10_800_000  # 10 x 0,90 x 1,20
        assert etat.prix_utilisateur_micros == 5_400_000

    def test_plafonds_viennent_des_reglages_en_centimes(self, service, reglages):
        reglages.valeurs = reglages.valeurs.model_copy(
            update={"plafond_organisme_centimes": 5_000, "plafond_utilisateur_centimes": 300}
        )
        etat = service.evaluer("a@example.com", "org-1")
        assert etat.plafond_organisme_micros == 50 * EUR
        assert etat.plafond_utilisateur_micros == 3 * EUR

    def test_lit_les_reglages_de_l_organisme(self, service, reglages):
        service.evaluer("a@example.com", "org-7")
        assert reglages.organismes_demandes == ["org-7"]

    def test_sans_organisme_pas_de_plafond_organisme(self, service, registre):
        registre.par_organisme["org-1"] = 999 * EUR
        etat = service.evaluer("super@example.com", None)
        assert etat.plafond_organisme_micros is None
        assert etat.prix_organisme_micros is None

    def test_un_autre_organisme_ne_compte_pas(self, service, registre):
        registre.par_organisme["org-2"] = 500 * EUR
        etat = service.evaluer("a@example.com", "org-1")
        assert etat.prix_organisme_micros == 0

    def test_periode_est_le_mois_calendaire_utc(self, service, registre):
        service.evaluer("a@example.com", "org-1", maintenant=datetime(2026, 12, 25, 23, 59, tzinfo=timezone.utc))
        debut, fin = registre.periodes[0]
        assert debut == datetime(2026, 12, 1, tzinfo=timezone.utc)
        assert fin == datetime(2027, 1, 1, tzinfo=timezone.utc)

    def test_changement_de_mois_repart_de_zero_par_la_periode(self, service, registre):
        service.evaluer("a@example.com", "org-1", maintenant=datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc))
        debut, _ = registre.periodes[0]
        assert debut == datetime(2026, 11, 1, tzinfo=timezone.utc)


class UtilisateurFactice:
    def __init__(self, email="a@example.com", organism_id="org-1"):
        self.email = email
        self.organism_id = organism_id


def installer_etat(monkeypatch, etat):
    class ServiceFactice:
        def evaluer(self, user_email, organism_id):
            return etat

    monkeypatch.setattr("app.api.dependencies.BudgetService", ServiceFactice)


class TestCheckBudget:

    @pytest.mark.asyncio
    async def test_laisse_passer_sous_les_plafonds(self, monkeypatch):
        from app.api.dependencies import check_budget
        installer_etat(monkeypatch, EtatBudget(1 * EUR, 20 * EUR, 5 * EUR, 20 * EUR))
        reponse = Response()
        utilisateur = UtilisateurFactice()
        assert await check_budget(reponse, utilisateur) is utilisateur
        assert "X-Budget-Warning" not in reponse.headers
        assert "X-Budget-Remaining" not in reponse.headers

    @pytest.mark.asyncio
    async def test_avertit_a_95_pour_cent(self, monkeypatch):
        from app.api.dependencies import check_budget
        installer_etat(monkeypatch, EtatBudget(1 * EUR, 20 * EUR, 19 * EUR, 20 * EUR))
        reponse = Response()
        await check_budget(reponse, UtilisateurFactice())
        assert reponse.headers["X-Budget-Warning"] == "true"
        assert reponse.headers["X-Budget-Remaining"] == "1.0"

    @pytest.mark.asyncio
    async def test_bloque_avec_402_quand_l_organisme_atteint_son_plafond(self, monkeypatch):
        from app.api.dependencies import check_budget
        installer_etat(monkeypatch, EtatBudget(1 * EUR, 20 * EUR, 20 * EUR, 20 * EUR))
        with pytest.raises(HTTPException) as erreur:
            await check_budget(Response(), UtilisateurFactice())
        assert erreur.value.status_code == 402
        assert "Budget mensuel dépassé" in erreur.value.detail
        assert "€20.0" in erreur.value.detail

    @pytest.mark.asyncio
    async def test_utilisateur_au_dessus_de_son_plafond_passe_avec_avertissement(self, monkeypatch):
        from app.api.dependencies import check_budget
        installer_etat(monkeypatch, EtatBudget(25 * EUR, 20 * EUR, 25 * EUR, 1000 * EUR))
        reponse = Response()
        await check_budget(reponse, UtilisateurFactice())
        assert reponse.headers["X-Budget-Warning"] == "true"
        assert reponse.headers["X-Budget-Remaining"] == "0.0"

    @pytest.mark.asyncio
    async def test_superadmin_sans_organisme_n_est_jamais_bloque_par_un_plafond_organisme(self, monkeypatch):
        from app.api.dependencies import check_budget
        installer_etat(monkeypatch, EtatBudget(1 * EUR, 20 * EUR))
        reponse = Response()
        await check_budget(reponse, UtilisateurFactice(organism_id=None))
        assert "X-Budget-Warning" not in reponse.headers
