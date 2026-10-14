"""Tests d'intégration des routes /reglages (taux, marge, plafonds).

Les documents de réglages ont des _id textuels : ils sont nettoyés par la fixture plutôt que par doc_tracker.
Le document global éventuellement présent en base de test est sauvegardé puis restauré.
"""

import pytest
from fastApiProject.app.tests.conftest import ID_ORG_TEST

ID_DOC_ORGANISME = f"organisme:{ID_ORG_TEST}"


@pytest.fixture(autouse=True)
def reglages_propres(mongo_access):
    collection = mongo_access.reglages_collection
    sauvegarde = collection.find_one({"_id": "global"})
    collection.delete_many({"_id": {"$in": ["global", ID_DOC_ORGANISME]}})
    yield
    collection.delete_many({"_id": {"$in": ["global", ID_DOC_ORGANISME]}})
    if sauvegarde is not None:
        collection.insert_one(sauvegarde)


class TestReglagesGlobaux:

    def test_valeurs_par_defaut_sans_document(self, client, superadmin_headers):
        reponse = client.get("/reglages", headers=superadmin_headers)
        assert reponse.status_code == 200, reponse.text
        corps = reponse.json()
        assert corps["plafond_organisme_centimes"] == 2_000
        assert corps["plafond_utilisateur_centimes"] == 2_000

    def test_modification_partielle_persistee(self, client, superadmin_headers):
        reponse = client.put("/reglages", json={"marge_bp": 2_000}, headers=superadmin_headers)
        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["marge_bp"] == 2_000

        relu = client.get("/reglages", headers=superadmin_headers).json()
        assert relu["marge_bp"] == 2_000
        assert relu["plafond_organisme_centimes"] == 2_000

    def test_valeur_invalide_refusee(self, client, superadmin_headers):
        reponse = client.put("/reglages", json={"taux_usd_eur_micros": 0}, headers=superadmin_headers)
        assert reponse.status_code == 422

    def test_champ_inconnu_refuse(self, client, superadmin_headers):
        reponse = client.put("/reglages", json={"inconnu": 1}, headers=superadmin_headers)
        assert reponse.status_code == 422

    def test_admin_ne_peut_ni_lire_ni_modifier_les_reglages_globaux(self, client, admin_headers):
        assert client.get("/reglages", headers=admin_headers).status_code == 403
        assert client.put("/reglages", json={"marge_bp": 1}, headers=admin_headers).status_code == 403


class TestReglagesOrganisme:

    def test_surcharge_puis_retour_a_la_valeur_globale(self, client, superadmin_headers):
        url = f"/reglages/organismes/{ID_ORG_TEST}"

        reponse = client.put(url, json={"plafond_organisme_centimes": 500}, headers=superadmin_headers)
        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["surcharges"] == {"plafond_organisme_centimes": 500}
        assert reponse.json()["effectifs"]["plafond_organisme_centimes"] == 500
        assert reponse.json()["effectifs"]["plafond_utilisateur_centimes"] == 2_000

        reponse = client.put(url, json={"plafond_organisme_centimes": None}, headers=superadmin_headers)
        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["surcharges"] == {}
        assert reponse.json()["effectifs"]["plafond_organisme_centimes"] == 2_000

    def test_la_surcharge_suit_le_changement_du_global(self, client, superadmin_headers):
        client.put("/reglages", json={"plafond_utilisateur_centimes": 3_000}, headers=superadmin_headers)
        reponse = client.get(f"/reglages/organismes/{ID_ORG_TEST}", headers=superadmin_headers)
        assert reponse.json()["effectifs"]["plafond_utilisateur_centimes"] == 3_000

    def test_organisme_inconnu_renvoie_404(self, client, superadmin_headers):
        reponse = client.put(
            "/reglages/organismes/000000000000000000000000", json={"marge_bp": 1}, headers=superadmin_headers
        )
        assert reponse.status_code == 404

    def test_admin_lit_son_organisme_mais_ne_modifie_pas(self, client, admin_headers, superadmin_headers):
        client.put(f"/reglages/organismes/{ID_ORG_TEST}", json={"marge_bp": 1_500}, headers=superadmin_headers)
        url = f"/reglages/organismes/{ID_ORG_TEST}"

        lecture = client.get(url, headers=admin_headers)
        assert lecture.status_code == 200, lecture.text
        assert lecture.json()["effectifs"]["marge_bp"] == 1_500

        ecriture = client.put(url, json={"marge_bp": 0}, headers=admin_headers)
        assert ecriture.status_code == 403

    def test_admin_ne_lit_pas_un_autre_organisme(self, client, admin_headers):
        reponse = client.get("/reglages/organismes/000000000000000000000000", headers=admin_headers)
        assert reponse.status_code == 403

    def test_formateur_n_a_pas_acces(self, client, formateur_headers):
        reponse = client.get(f"/reglages/organismes/{ID_ORG_TEST}", headers=formateur_headers)
        assert reponse.status_code == 403
