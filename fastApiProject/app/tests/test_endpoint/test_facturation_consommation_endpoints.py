"""Tests d'intégration de la facturation mensuelle de la consommation : brouillons générés depuis le registre."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from bson import ObjectId

from fastApiProject.app.tests.conftest import ID_ORG_TEST

ORG = str(ID_ORG_TEST)
EMAIL = "test.facturation.conso@test.com"
USD = 1_000_000
ID_DOC_ORGANISME = f"organisme:{ID_ORG_TEST}"
ID_EMETTEUR_TEST = ObjectId()


def periode_precedente():
    """(AAAA-MM, date au milieu de ce mois) du dernier mois terminé."""
    aujourd_hui = datetime.now(timezone.utc).date()
    dernier_jour = aujourd_hui.replace(day=1) - timedelta(days=1)
    periode = f"{dernier_jour.year}-{dernier_jour.month:02d}"
    milieu = datetime(dernier_jour.year, dernier_jour.month, 15, tzinfo=timezone.utc)
    return periode, milieu


@pytest.fixture(autouse=True)
def etat_propre(mongo_access):
    registre = mongo_access.consommation_collection
    reglages = mongo_access.reglages_collection
    factures = mongo_access.facture_collection
    organismes = mongo_access.organismes_collection
    sauvegarde = list(reglages.find({"_id": {"$in": ["global", "facturation"]}}))

    def nettoyer():
        registre.delete_many({"organism_id": ORG})
        registre.delete_many({"user_email": EMAIL})
        reglages.delete_many({"_id": {"$in": ["global", "facturation", ID_DOC_ORGANISME]}})
        factures.delete_many({"source": "consommation", "client_id": ORG})
        organismes.delete_many({"_id": ID_EMETTEUR_TEST})

    nettoyer()
    organismes.insert_one({"_id": ID_EMETTEUR_TEST, "nom": "Plateforme de test facturation", "name": f"plateforme-{ID_EMETTEUR_TEST}"})
    yield
    nettoyer()
    if sauvegarde:
        reglages.insert_many(sauvegarde)


def semer(mongo_access, micros_usd, finalisee_at):
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(
            organism_id=ORG,
            user_email=EMAIL,
            type=TypeConsommation.TEXT,
            modelused="gpt-4o-mini",
            tokens_in=100,
            tokens_out=50,
            statut=StatutConsommation.FINALISEE,
            cout_statut=StatutCout.FOURNI,
            cost_usd_micros=micros_usd,
            request_id=uuid.uuid4().hex,
            created_at=finalisee_at,
            finalisee_at=finalisee_at,
        ).model_dump()
    )


def preparer_reglages(client, superadmin_headers, taux=1_000_000, marge_bp=0):
    reponse = client.put("/reglages", json={"taux_usd_eur_micros": taux, "marge_bp": marge_bp}, headers=superadmin_headers)
    assert reponse.status_code == 200, reponse.text
    reponse = client.put("/reglages/facturation", json={"emetteur_id": str(ID_EMETTEUR_TEST)}, headers=superadmin_headers)
    assert reponse.status_code == 200, reponse.text


def generer(client, headers, periode):
    return client.post("/factures/consommation/generer", json={"periode": periode}, headers=headers)


class TestReglageEmetteur:
    def test_non_defini_par_defaut(self, client, superadmin_headers):
        reponse = client.get("/reglages/facturation", headers=superadmin_headers)
        assert reponse.status_code == 200
        assert reponse.json()["emetteur_id"] is None

    def test_definition_et_lecture(self, client, superadmin_headers):
        reponse = client.put("/reglages/facturation", json={"emetteur_id": str(ID_EMETTEUR_TEST)}, headers=superadmin_headers)
        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["emetteur_id"] == str(ID_EMETTEUR_TEST)
        assert client.get("/reglages/facturation", headers=superadmin_headers).json()["emetteur_id"] == str(ID_EMETTEUR_TEST)

    def test_organisme_introuvable_refuse(self, client, superadmin_headers):
        reponse = client.put("/reglages/facturation", json={"emetteur_id": str(ObjectId())}, headers=superadmin_headers)
        assert reponse.status_code == 400

    def test_identifiant_invalide_refuse(self, client, superadmin_headers):
        reponse = client.put("/reglages/facturation", json={"emetteur_id": "pas-un-id"}, headers=superadmin_headers)
        assert reponse.status_code == 422

    def test_un_admin_ne_peut_ni_lire_ni_modifier(self, client, admin_headers):
        assert client.get("/reglages/facturation", headers=admin_headers).status_code == 403
        reponse = client.put("/reglages/facturation", json={"emetteur_id": str(ID_EMETTEUR_TEST)}, headers=admin_headers)
        assert reponse.status_code == 403


class TestGenerationEndpoint:
    def test_reserve_au_superadmin(self, client, admin_headers):
        periode, _ = periode_precedente()
        assert generer(client, admin_headers, periode).status_code == 403

    def test_requiert_une_authentification(self, client):
        periode, _ = periode_precedente()
        reponse = client.post("/factures/consommation/generer", json={"periode": periode})
        assert reponse.status_code in (401, 403)

    def test_periode_invalide(self, client, superadmin_headers):
        assert generer(client, superadmin_headers, "2026-13").status_code == 422
        assert generer(client, superadmin_headers, "octobre").status_code == 422

    def test_emetteur_non_defini(self, client, superadmin_headers):
        periode, _ = periode_precedente()
        reponse = generer(client, superadmin_headers, periode)
        assert reponse.status_code == 400
        assert "émetteur" in reponse.json()["message"]

    def test_mois_courant_refuse(self, client, superadmin_headers):
        preparer_reglages(client, superadmin_headers)
        maintenant = datetime.now(timezone.utc)
        reponse = generer(client, superadmin_headers, f"{maintenant.year}-{maintenant.month:02d}")
        assert reponse.status_code == 400

    def test_cree_un_brouillon_au_prix_facture(self, client, superadmin_headers, mongo_access):
        periode, milieu = periode_precedente()
        preparer_reglages(client, superadmin_headers, taux=500_000, marge_bp=2_000)
        semer(mongo_access, 10 * USD, milieu)

        reponse = generer(client, superadmin_headers, periode)

        assert reponse.status_code == 200, reponse.text
        corps = reponse.json()
        assert len(corps["crees"]) == 1
        cree = corps["crees"][0]
        assert cree["organism_id"] == ORG
        # 10 USD x 0,50 x 1,20 = 6 EUR HT, 7,20 EUR TTC
        assert cree["total_ht_cents"] == 600
        assert cree["total_ttc_cents"] == 720
        facture = mongo_access.facture_collection.find_one({"source": "consommation", "client_id": ORG})
        assert facture["statut"] == "brouillon"
        assert facture["numero"] is None
        assert facture["emetteur_id"] == str(ID_EMETTEUR_TEST)
        assert facture["periode_facturation"] == periode
        assert facture["consommation"]["taux_usd_eur_micros"] == 500_000
        assert facture["consommation"]["marge_bp"] == 2_000
        assert len(facture["lignes"]) == 1

    def test_relancer_ne_cree_pas_de_doublon(self, client, superadmin_headers, mongo_access):
        periode, milieu = periode_precedente()
        preparer_reglages(client, superadmin_headers)
        semer(mongo_access, 4 * USD, milieu)

        premier = generer(client, superadmin_headers, periode).json()
        second = generer(client, superadmin_headers, periode).json()

        assert len(premier["crees"]) == 1
        assert second["crees"] == []
        assert len(second["deja_factures"]) == 1
        assert mongo_access.facture_collection.count_documents({"source": "consommation", "client_id": ORG}) == 1

    def test_les_lignes_d_un_autre_mois_ne_comptent_pas(self, client, superadmin_headers, mongo_access):
        periode, milieu = periode_precedente()
        preparer_reglages(client, superadmin_headers)
        semer(mongo_access, 4 * USD, milieu)
        semer(mongo_access, 50 * USD, milieu - timedelta(days=40))

        corps = generer(client, superadmin_headers, periode).json()

        assert corps["crees"][0]["total_ht_cents"] == 400

    def test_aucune_consommation_ne_cree_rien(self, client, superadmin_headers, mongo_access):
        periode, _ = periode_precedente()
        preparer_reglages(client, superadmin_headers)

        corps = generer(client, superadmin_headers, periode).json()

        for cree in corps["crees"]:
            assert cree["organism_id"] != ORG
        assert mongo_access.facture_collection.count_documents({"source": "consommation", "client_id": ORG}) == 0
