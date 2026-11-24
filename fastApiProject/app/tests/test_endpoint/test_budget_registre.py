"""Tests d'intégration du budget calculé sur le registre de consommation.

Plafond dur par organisme (402), plafond souple par utilisateur (avertissement), conversion en euros avec taux et
marge, période du mois. EdenAI est simulé ; le registre et les réglages de l'organisme de test sont remis à zéro
avant et après chaque test (le document global de réglages est sauvegardé puis restauré).
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.tests.conftest import ID_ORG_TEST

ORG = str(ID_ORG_TEST)
AUTRE_ORG = "autre-organisme-budget"
EMAIL_ADMIN = "test.admin@test.com"
USD = 1_000_000  # un dollar en micro-dollars
ID_DOC_ORGANISME = f"organisme:{ID_ORG_TEST}"
URL_PROMPT = "/prompts/create_prompt/gpt-4o-mini?page=test_budget"


@pytest.fixture(autouse=True)
def etat_propre(mongo_access):
    registre = mongo_access.consommation_collection
    reglages = mongo_access.reglages_collection
    sauvegarde = reglages.find_one({"_id": "global"})

    def nettoyer():
        registre.delete_many({"organism_id": {"$in": [ORG, AUTRE_ORG]}})
        registre.delete_many({"user_email": EMAIL_ADMIN})
        reglages.delete_many({"_id": {"$in": ["global", ID_DOC_ORGANISME]}})

    nettoyer()
    yield
    nettoyer()
    if sauvegarde is not None:
        reglages.insert_one(sauvegarde)


class FournisseurSimule:
    """Remplace l'appel HTTP à EdenAI et compte les appels. Chaque appel texte coûte 0,0005 USD."""

    def __init__(self):
        self.appels = 0

    async def post(self, *args, **kwargs):
        self.appels += 1
        reponse = type("ReponseSimulee", (), {
            "status_code": 200,
            "json": lambda self: {"openai": {"generated_text": "Réponse simulée", "status": "success", "cost": 0.0005}},
        })()
        return reponse


@pytest.fixture
def fournisseur(monkeypatch):
    faux = FournisseurSimule()
    monkeypatch.setattr("app.connector.eden_client.envoyer_edenai_avec_reessai", faux.post)
    return faux


def regler(client, entetes_superadmin, taux=1_000_000, marge_bp=0, plafond_organisme=None, plafond_utilisateur=None):
    """Fixe le taux et la marge globaux, et les plafonds de l'organisme de test."""
    reponse = client.put(
        "/reglages", json={"taux_usd_eur_micros": taux, "marge_bp": marge_bp}, headers=entetes_superadmin
    )
    assert reponse.status_code == 200, reponse.text
    surcharges = {}
    if plafond_organisme is not None:
        surcharges["plafond_organisme_centimes"] = plafond_organisme
    if plafond_utilisateur is not None:
        surcharges["plafond_utilisateur_centimes"] = plafond_utilisateur
    if surcharges:
        reponse = client.put(f"/reglages/organismes/{ORG}", json=surcharges, headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text


def semer(mongo_access, micros_usd, organism_id=ORG, user_email=EMAIL_ADMIN, statut="finalisee", finalisee_at=None):
    """Écrit directement une ligne dans le registre."""
    maintenant = datetime.now(timezone.utc)
    champs = {
        "organism_id": organism_id,
        "user_email": user_email,
        "type": TypeConsommation.TEXT,
        "modelused": "gpt-4o-mini",
        "request_id": uuid.uuid4().hex,
        "created_at": maintenant,
    }
    if statut == "finalisee":
        champs.update(
            statut=StatutConsommation.FINALISEE,
            cout_statut=StatutCout.FOURNI,
            cost_usd_micros=micros_usd,
            finalisee_at=finalisee_at or maintenant,
        )
    else:
        champs.update(
            statut=StatutConsommation.RESERVEE,
            cout_statut=StatutCout.ESTIME,
            reserved_usd_micros=micros_usd,
        )
    mongo_access.consommation_collection.insert_one(LigneConsommation(**champs).model_dump())


def demander(client, headers, suivi_documents):
    reponse = client.post(URL_PROMPT, data={"user_prompt": "Bonjour"}, headers=headers)
    if reponse.status_code == 201:
        suivi_documents.suivre_document("prompt", reponse.json().get("id") or reponse.json().get("_id"))
    return reponse


class TestPlafondOrganisme:

    def test_organisme_au_plafond_est_bloque_sans_appeler_le_fournisseur(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)  # 10 EUR
        semer(mongo_access, 10 * USD)

        reponse = demander(client, entetes_admin, suivi_documents)

        assert reponse.status_code == 402, reponse.text
        assert "Budget mensuel dépassé" in reponse.json()["detail"]
        assert "€10.0" in reponse.json()["detail"]
        assert fournisseur.appels == 0

    def test_le_plafond_bloque_aussi_un_autre_utilisateur_de_l_organisme(
        self, client, formateur_headers, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)
        semer(mongo_access, 10 * USD, user_email="quelquun.d.autre@test.com")

        reponse = client.post(URL_PROMPT, data={"user_prompt": "Bonjour"}, headers=formateur_headers)

        assert reponse.status_code == 402, reponse.text
        assert fournisseur.appels == 0

    def test_une_reservation_ouverte_compte_dans_le_plafond(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)
        semer(mongo_access, 10 * USD, statut="reservee")

        assert demander(client, entetes_admin, suivi_documents).status_code == 402

    def test_la_consommation_d_un_autre_organisme_ne_compte_pas(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)
        semer(mongo_access, 1000 * USD, organism_id=AUTRE_ORG, user_email="autre@autre.com")

        assert demander(client, entetes_admin, suivi_documents).status_code == 201

    def test_la_consommation_du_mois_precedent_ne_compte_pas(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)
        semer(mongo_access, 10 * USD, finalisee_at=datetime.now(timezone.utc) - timedelta(days=40))

        assert demander(client, entetes_admin, suivi_documents).status_code == 201

    def test_la_marge_majore_le_prix(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, marge_bp=2_500, plafond_organisme=1_000)  # +25 %
        semer(mongo_access, 8 * USD)  # 8 USD x 1,25 = 10 EUR

        assert demander(client, entetes_admin, suivi_documents).status_code == 402

    def test_le_taux_de_change_s_applique(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, taux=500_000, plafond_organisme=1_000)
        semer(mongo_access, 15 * USD)  # 15 USD x 0,50 = 7,50 EUR, sous le plafond

        reponse = demander(client, entetes_admin, suivi_documents)

        assert reponse.status_code == 201, reponse.text
        assert "X-Budget-Warning" not in reponse.headers

    def test_la_ligne_ecrite_par_un_appel_compte_pour_le_suivant(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)
        semer(mongo_access, 9_999_800)  # 9,9998 EUR : l'appel suivant (0,0005 USD) franchit le plafond

        premier = demander(client, entetes_admin, suivi_documents)
        second = demander(client, entetes_admin, suivi_documents)

        assert premier.status_code == 201, premier.text
        assert second.status_code == 402, second.text
        assert fournisseur.appels == 1

    def test_plafond_organisme_a_zero_bloque_tout(
        self, client, entetes_admin, entetes_superadmin, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=0)

        assert demander(client, entetes_admin, suivi_documents).status_code == 402
        assert fournisseur.appels == 0

    def test_superadmin_sans_organisme_n_est_pas_bloque_par_un_plafond_organisme(
        self, client, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000)
        semer(mongo_access, 1000 * USD)

        assert demander(client, entetes_superadmin, suivi_documents).status_code == 201


class TestAvertissements:

    def test_avertissement_a_95_pour_cent_du_plafond_de_l_organisme(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000, plafond_utilisateur=100_000)
        semer(mongo_access, 9_600_000, user_email="quelquun.d.autre@test.com")  # 9,60 EUR sur 10

        reponse = demander(client, entetes_admin, suivi_documents)

        assert reponse.status_code == 201, reponse.text
        assert reponse.headers.get("X-Budget-Warning") == "true"
        assert float(reponse.headers["X-Budget-Remaining"]) == pytest.approx(0.4, abs=0.001)

    def test_aucun_en_tete_sous_le_seuil(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=1_000, plafond_utilisateur=1_000)
        semer(mongo_access, 1 * USD)

        reponse = demander(client, entetes_admin, suivi_documents)

        assert reponse.status_code == 201, reponse.text
        assert "X-Budget-Warning" not in reponse.headers
        assert "X-Budget-Remaining" not in reponse.headers

    def test_plafond_utilisateur_depasse_avertit_sans_bloquer(
        self, client, entetes_admin, entetes_superadmin, mongo_access, suivi_documents, fournisseur
    ):
        regler(client, entetes_superadmin, plafond_organisme=100_000, plafond_utilisateur=100)  # utilisateur : 1 EUR
        semer(mongo_access, 5 * USD)

        reponse = demander(client, entetes_admin, suivi_documents)

        assert reponse.status_code == 201, reponse.text
        assert reponse.headers.get("X-Budget-Warning") == "true"
        assert reponse.headers.get("X-Budget-Remaining") == "0.0"
        assert fournisseur.appels == 1
