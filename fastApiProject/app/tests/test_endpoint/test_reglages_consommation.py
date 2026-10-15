"""Tests d'intégration des routes de lecture de la consommation du mois par organisme (écran de budget)."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)

from fastApiProject.app.tests.conftest import ID_ORG_TEST

ORG = str(ID_ORG_TEST)
AUTRE_ORG = "autre-organisme-ecran-budget"
EMAIL = "test.admin@test.com"
USD = 1_000_000
ID_DOC_ORGANISME = f"organisme:{ID_ORG_TEST}"


@pytest.fixture(autouse=True)
def etat_propre(mongo_access):
    registre = mongo_access.consommation_collection
    reglages = mongo_access.reglages_collection
    sauvegarde = reglages.find_one({"_id": "global"})

    def nettoyer():
        registre.delete_many({"organism_id": {"$in": [ORG, AUTRE_ORG]}})
        registre.delete_many({"user_email": EMAIL})
        reglages.delete_many({"_id": {"$in": ["global", ID_DOC_ORGANISME]}})

    nettoyer()
    yield
    nettoyer()
    if sauvegarde is not None:
        reglages.insert_one(sauvegarde)


def semer(
    mongo_access, micros_usd, organism_id=ORG, statut="finalisee", finalisee_at=None
):
    maintenant = datetime.now(timezone.utc)
    champs = {
        "organism_id": organism_id,
        "user_email": EMAIL,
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
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(**champs).model_dump()
    )


def regler(
    client, superadmin_headers, taux=1_000_000, marge_bp=0, plafond_organisme=None
):
    reponse = client.put(
        "/reglages",
        json={"taux_usd_eur_micros": taux, "marge_bp": marge_bp},
        headers=superadmin_headers,
    )
    assert reponse.status_code == 200, reponse.text
    if plafond_organisme is not None:
        reponse = client.put(
            f"/reglages/organismes/{ORG}",
            json={"plafond_organisme_centimes": plafond_organisme},
            headers=superadmin_headers,
        )
        assert reponse.status_code == 200, reponse.text


def lire(client, headers, org_id=ORG):
    return client.get(f"/reglages/organismes/{org_id}/consommation", headers=headers)


class TestConsommationOrganisme:
    def test_somme_les_lignes_finalisees_et_les_reservations(
        self, client, superadmin_headers, mongo_access
    ):
        regler(client, superadmin_headers)
        semer(mongo_access, 2 * USD)
        semer(mongo_access, 1 * USD, statut="reservee")

        reponse = lire(client, superadmin_headers)

        assert reponse.status_code == 200, reponse.text
        corps = reponse.json()
        assert corps["consomme_centimes"] == 200
        assert corps["reserve_centimes"] == 100
        assert corps["engage_centimes"] == 300
        assert corps["plafond_centimes"] == 2_000
        assert corps["depasse"] is False

    def test_la_marge_et_le_taux_s_appliquent(
        self, client, superadmin_headers, mongo_access
    ):
        regler(client, superadmin_headers, taux=500_000, marge_bp=2_000)
        semer(mongo_access, 10 * USD)

        corps = lire(client, superadmin_headers).json()

        assert corps["consomme_centimes"] == 600  # 10 x 0,50 x 1,20 = 6 EUR

    def test_signale_le_plafond_atteint(self, client, superadmin_headers, mongo_access):
        regler(client, superadmin_headers, plafond_organisme=300)
        semer(mongo_access, 3 * USD)

        corps = lire(client, superadmin_headers).json()

        assert corps["depasse"] is True
        assert corps["plafond_centimes"] == 300

    def test_les_surcharges_sont_renvoyees(self, client, superadmin_headers):
        regler(client, superadmin_headers, plafond_organisme=750)

        corps = lire(client, superadmin_headers).json()

        assert corps["surcharges"] == {"plafond_organisme_centimes": 750}

    def test_un_autre_organisme_et_le_mois_precedent_ne_comptent_pas(
        self, client, superadmin_headers, mongo_access
    ):
        regler(client, superadmin_headers)
        semer(mongo_access, 5 * USD, organism_id=AUTRE_ORG)
        semer(
            mongo_access,
            4 * USD,
            finalisee_at=datetime.now(timezone.utc) - timedelta(days=45),
        )

        corps = lire(client, superadmin_headers).json()

        assert corps["consomme_centimes"] == 0

    def test_admin_lit_son_organisme(self, client, admin_headers, mongo_access):
        semer(mongo_access, 1 * USD)

        reponse = lire(client, admin_headers)

        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["engage_centimes"] > 0

    def test_admin_ne_lit_pas_un_autre_organisme(self, client, admin_headers):
        assert (
            lire(client, admin_headers, org_id="000000000000000000000000").status_code
            == 403
        )

    def test_formateur_n_a_pas_acces(self, client, formateur_headers):
        assert lire(client, formateur_headers).status_code == 403

    def test_organisme_inconnu_pour_le_superadmin(self, client, superadmin_headers):
        assert (
            lire(
                client, superadmin_headers, org_id="000000000000000000000000"
            ).status_code
            == 404
        )


class TestApercuDesOrganismes:
    def test_liste_l_organisme_de_test_avec_sa_consommation(
        self, client, superadmin_headers, mongo_access
    ):
        regler(client, superadmin_headers, plafond_organisme=1_000)
        semer(mongo_access, 2 * USD)

        reponse = client.get("/reglages/consommation", headers=superadmin_headers)

        assert reponse.status_code == 200, reponse.text
        lignes = [ligne for ligne in reponse.json() if ligne["organism_id"] == ORG]
        assert len(lignes) == 1
        ligne = lignes[0]
        assert ligne["nom"]
        assert ligne["consomme_centimes"] == 200
        assert ligne["plafond_centimes"] == 1_000
        assert ligne["surcharges"] == {"plafond_organisme_centimes": 1_000}

    def test_reserve_au_superadmin(self, client, admin_headers, formateur_headers):
        assert (
            client.get("/reglages/consommation", headers=admin_headers).status_code
            == 403
        )
        assert (
            client.get("/reglages/consommation", headers=formateur_headers).status_code
            == 403
        )
