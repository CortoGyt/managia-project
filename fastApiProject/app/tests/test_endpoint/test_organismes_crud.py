"""
Tests des endpoints CRUD des organismes : création (avec préférences par défaut), lecture, liste,
mise à jour, suppression, droits d'accès et champs légaux.
"""

import pytest
from app.utils.id_utils import vers_object_id

ID_INEXISTANT = "000000000000000000000000"


def _creer_organisme(client, entetes, suivi_documents, mongo_access, donnees):
    """Crée l'organisme (201), le suit pour le nettoyage avec ses préférences, et renvoie son identifiant."""
    response = client.post("/organismes/", json=donnees, headers=entetes)
    assert response.status_code == 201, response.text
    org_id = response.json().get("_id") or response.json().get("id")
    suivi_documents.suivre_document("organismes", org_id)
    pref = mongo_access.preference_collection.find_one({"organism_id": vers_object_id(org_id)})
    if pref:
        suivi_documents.suivre_document("preference", pref["_id"])
    return org_id


@pytest.mark.organismes
class TestCrudDesOrganismes:
    """Tests du cycle de vie CRUD complet pour les Organismes."""

    @pytest.fixture
    def donnees_organisme_valides(self):
        """Données d'organisme valides pour les tests."""
        return {
            "nom": "Test Organisation",
            "adresse": "123 Test Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "test@testorg.com",
            "org_code": "TESTORG"
        }

    @pytest.fixture
    def entetes_superadmin(self, tokens_de_connexion):
        """En-têtes avec autorisation superadmin."""
        return {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

    @pytest.fixture
    def formateur_headers(self, tokens_de_connexion):
        """En-têtes avec autorisation formateur."""
        return {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

    # --- CRÉATION ---

    def test_le_superadmin_cree_puis_relit_un_organisme(
        self, client, donnees_organisme_valides, entetes_superadmin, suivi_documents, mongo_access
    ):
        """L'organisme créé se relit avec les champs envoyés ; sans champs légaux, le pays vaut FR."""
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, donnees_organisme_valides)

        response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert response.status_code == 200
        data = response.json()
        for cle, valeur in donnees_organisme_valides.items():
            assert data.get(cle) == valeur
        assert data.get("pays") == "FR"
        assert data.get("siren") is None
        assert data.get("iban") is None

    def test_la_creation_cree_les_preferences_par_defaut(
        self, client, donnees_organisme_valides, entetes_superadmin, suivi_documents, mongo_access
    ):
        """Un organisme créé reçoit aussitôt ses préférences."""
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, donnees_organisme_valides)

        pref = mongo_access.preference_collection.find_one({"organism_id": vers_object_id(org_id)})
        assert pref is not None

    def test_la_creation_refusee_si_le_corps_est_invalide(self, client, donnees_organisme_valides, entetes_superadmin):
        """Champ obligatoire absent, contact invalide, corps vide ou SIREN invalide : 422."""
        sans_nom = donnees_organisme_valides.copy()
        del sans_nom["nom"]
        contact_invalide = donnees_organisme_valides.copy()
        contact_invalide["contact"] = "not-an-email"
        siren_invalide = donnees_organisme_valides.copy()
        siren_invalide["siren"] = "123456789"

        for corps in (sans_nom, contact_invalide, {}, siren_invalide):
            response = client.post("/organismes/", json=corps, headers=entetes_superadmin)
            assert response.status_code == 422, response.text

    def test_un_mot_de_passe_d_admin_invalide_ne_cree_pas_l_organisme(self, client, entetes_superadmin, mongo_access):
        """L'organisme n'est pas créé si le mot de passe de l'admin create_new est invalide."""
        org_name = f"Org_Invalid_Admin_Password_{id(self)}"
        payload = {
            "nom": org_name,
            "adresse": "123 Password Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "invalid-admin@testorg.com",
            "org_code": "TESTORG",
            "admin_assignment": {
                "mode": "create_new",
                "email": "invalid-admin-user@testorg.com",
                "password": "alllowercase",  # pragma: allowlist secret
                "prenom": "Test",
                "nom": "Admin",
            },
        }

        response = client.post("/organismes/", json=payload, headers=entetes_superadmin)

        assert response.status_code == 400
        assert mongo_access.organismes_collection.find_one({"nom": org_name}) is None

    # --- LECTURE ET DROITS ---

    def test_le_superadmin_liste_les_organismes(
        self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access
    ):
        """La liste du SuperAdmin contient l'organisme qui vient d'être créé."""
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, donnees_organisme_valides)

        response = client.get("/organismes/", headers=entetes_superadmin)
        assert response.status_code == 200
        identifiants = []
        for organisme in response.json():
            identifiants.append(organisme.get("_id") or organisme.get("id"))
        assert org_id in identifiants

    def test_le_formateur_est_refuse_partout(self, client, donnees_organisme_valides, formateur_headers):
        """Création, liste, modification et suppression sont réservées au SuperAdmin."""
        assert client.post("/organismes/", json=donnees_organisme_valides, headers=formateur_headers).status_code == 403
        assert client.get("/organismes/", headers=formateur_headers).status_code == 403
        assert client.put(
            f"/organismes/{ID_INEXISTANT}", json={"nom": "New Name"}, headers=formateur_headers
        ).status_code == 403
        assert client.delete(f"/organismes/{ID_INEXISTANT}", headers=formateur_headers).status_code == 403

    def test_un_organisme_inexistant_repond_404(self, client, entetes_superadmin):
        """Lecture, modification et suppression d'un organisme inexistant : 404."""
        url = f"/organismes/{ID_INEXISTANT}"
        assert client.get(url, headers=entetes_superadmin).status_code == 404
        assert client.put(url, json={"nom": "New Name"}, headers=entetes_superadmin).status_code == 404
        assert client.delete(url, headers=entetes_superadmin).status_code == 404

    def test_un_identifiant_mal_forme_est_refuse(self, client, entetes_superadmin):
        """Un identifiant qui n'est pas un ObjectId : 400."""
        response = client.get("/organismes/invalid-id-format", headers=entetes_superadmin)
        assert response.status_code == 400

    # --- MISE À JOUR ---

    def test_la_mise_a_jour_partielle_conserve_le_reste(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """Seuls les champs envoyés changent : l'adresse et les champs légaux restent."""
        org_data = {
            "nom": f"Org_Preserve_{id(self)}",
            "adresse": "5 Preserve Street",
            "ville": "Bruxelles",
            "code_postal": "1000",
            "contact": "preserve@test.com",
            "org_code": f"PRESERVE{id(self)%1000}",
            "siren": "443061841",
            "bic": "AGRIFRPP",
            "pays": "BE"
        }
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, org_data)

        update_response = client.put(
            f"/organismes/{org_id}", json={"nom": "Updated Org Name", "ville": "Anvers"}, headers=entetes_superadmin
        )
        assert update_response.status_code == 200

        get_data = client.get(f"/organismes/{org_id}", headers=entetes_superadmin).json()
        assert get_data.get("nom") == "Updated Org Name"
        assert get_data.get("ville") == "Anvers"
        assert get_data.get("adresse") == "5 Preserve Street"
        assert get_data.get("siren") == "443061841"
        assert get_data.get("bic") == "AGRIFRPP"
        assert get_data.get("pays") == "BE"

    def test_la_mise_a_jour_refusee_si_un_champ_est_invalide(
        self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access
    ):
        """Contact invalide ou SIREN invalide à la mise à jour : 422."""
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, donnees_organisme_valides)
        url = f"/organismes/{org_id}"

        assert client.put(url, json={"contact": "invalid-email"}, headers=entetes_superadmin).status_code == 422
        assert client.put(url, json={"siren": "123456789"}, headers=entetes_superadmin).status_code == 422

    def test_la_mise_a_jour_ajoute_les_champs_legaux(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """Des champs légaux ajoutés à un organisme qui n'en avait pas sont enregistrés."""
        org_data = {
            "nom": f"Org_AddLegal_{id(self)}",
            "adresse": "6 AddLegal Street",
            "ville": "Nice",
            "code_postal": "06000",
            "contact": "addlegal@test.com",
            "org_code": f"ADDLEGAL{id(self)%1000}"
        }
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, org_data)

        update_data = {
            "siren": "443061841",
            "iban": "FR7630006000011234567890189",
            "pays": "FR"
        }
        update_response = client.put(f"/organismes/{org_id}", json=update_data, headers=entetes_superadmin)
        assert update_response.status_code == 200

        get_data = client.get(f"/organismes/{org_id}", headers=entetes_superadmin).json()
        assert get_data.get("siren") == "443061841"
        assert get_data.get("iban") == "FR7630006000011234567890189"
        assert get_data.get("pays") == "FR"

    def test_un_champ_legal_envoye_a_null_est_efface(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """Un champ légal envoyé à null disparaît ; un champ non envoyé ne change pas ; le pays reste."""
        org_data = {
            "nom": f"Org_Effacement_{id(self)}",
            "adresse": "5 Effacement Street",
            "ville": "Brest",
            "code_postal": "29200",
            "contact": "effacement@test.com",
            "org_code": f"EFFAC{id(self)%1000}",
            "siren": "443061841",
            "siret": "44306184100047",
            "iban": "FR7630006000011234567890189",
        }
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, org_data)

        modification = client.put(
            f"/organismes/{org_id}",
            json={"siren": None, "iban": None, "pays": None},
            headers=entetes_superadmin,
        )
        assert modification.status_code == 200, modification.text

        relu = client.get(f"/organismes/{org_id}", headers=entetes_superadmin).json()
        assert "siren" not in relu
        assert "iban" not in relu
        assert relu.get("siret") == "44306184100047"
        assert relu.get("pays") == "FR"
        assert relu.get("nom") == org_data["nom"]

    # --- SUPPRESSION ---

    def test_le_superadmin_supprime_un_organisme(
        self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access
    ):
        """L'organisme supprimé n'est plus lisible."""
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, donnees_organisme_valides)

        response = client.delete(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert response.status_code == 200

        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 404

    # --- CHAMPS LÉGAUX ---

    def test_la_creation_normalise_les_champs_legaux_valides(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """Création avec champs légaux valides, normalisation (espaces ôtés)."""
        org_data = {
            "nom": f"Org_Legal_1_{id(self)}",
            "adresse": "1 Legal Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "legal1@test.com",
            "org_code": f"LEGAL1{id(self)%1000}",
            "siren": "443 061 841",  # Avec espaces
            "siret": "44306184100047",
            "tva_intracom": "FR00443061841",
            "iban": "FR76 3000 6000 0112 3456 7890 189",  # Avec espaces
            "bic": "AGRIFRPP",
            "pays": "FR"
        }
        org_id = _creer_organisme(client, entetes_superadmin, suivi_documents, mongo_access, org_data)

        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 200
        get_data = get_response.json()
        assert get_data.get("siren") == "443061841"  # Espaces supprimés
        assert get_data.get("siret") == "44306184100047"
        assert get_data.get("tva_intracom") == "FR00443061841"
        assert get_data.get("iban") == "FR7630006000011234567890189"  # Espaces supprimés
        assert get_data.get("bic") == "AGRIFRPP"
        assert get_data.get("pays") == "FR"
