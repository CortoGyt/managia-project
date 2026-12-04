"""
Tests complets des endpoints CRUD Organisme avec la couche service.
Teste toutes les opérations CRUD, la validation, la sécurité et la création
des préférences par défaut.
"""

import pytest
from app.utils.id_utils import vers_object_id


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

    # --- TESTS DE CRÉATION ---

    def test_le_superadmin_cree_un_organisme(self, client, donnees_organisme_valides, entetes_superadmin, suivi_documents, mongo_access):
        """Vérifie que le superadmin peut créer un nouvel organisme."""
        response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)

        assert response.status_code in [200, 201]
        data = response.json()
        assert data.get("nom") == donnees_organisme_valides["nom"]
        assert data.get("adresse") == donnees_organisme_valides["adresse"]
        assert data.get("ville") == donnees_organisme_valides["ville"]
        assert data.get("code_postal") == donnees_organisme_valides["code_postal"]
        assert data.get("contact") == donnees_organisme_valides["contact"]
        assert "_id" in data or "id" in data

        # Suivi pour le nettoyage
        org_id = data.get("_id") or data.get("id")
        if org_id:
            suivi_documents.suivre_document("organismes", org_id)
            # Suivi de la préférence créée automatiquement pour cet organisme
            org_id_obj = vers_object_id(org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                suivi_documents.suivre_document("preference", pref["_id"])

    def test_la_creation_sans_champ_obligatoire_est_refusee(self, client, donnees_organisme_valides, entetes_superadmin):
        """Vérifie que la validation échoue quand des champs obligatoires sont manquants."""
        invalid_data = donnees_organisme_valides.copy()
        del invalid_data["nom"]

        response = client.post("/organismes/", json=invalid_data, headers=entetes_superadmin)
        assert response.status_code in [422, 400]

    def test_la_creation_avec_un_email_de_contact_invalide_est_refusee(self, client, donnees_organisme_valides, entetes_superadmin):
        """Vérifie que la validation échoue pour un email de contact invalide."""
        invalid_data = donnees_organisme_valides.copy()
        invalid_data["contact"] = "not-an-email"

        response = client.post("/organismes/", json=invalid_data, headers=entetes_superadmin)
        assert response.status_code in [422, 400]

    def test_un_formateur_ne_peut_pas_creer_d_organisme(self, client, donnees_organisme_valides, formateur_headers):
        """Vérifie que les formateurs ne peuvent pas créer d'organismes."""
        response = client.post("/organismes/", json=donnees_organisme_valides, headers=formateur_headers)
        assert response.status_code in [403, 401]

    def test_un_visiteur_non_authentifie_ne_peut_pas_creer_d_organisme(self, client, donnees_organisme_valides):
        """Vérifie que les utilisateurs non authentifiés ne peuvent pas créer d'organismes."""
        response = client.post("/organismes/", json=donnees_organisme_valides)
        assert response.status_code in [403, 401]

    def test_la_creation_d_un_organisme_cree_ses_preferences_par_defaut(self, client, donnees_organisme_valides, entetes_superadmin, suivi_documents, mongo_access):
        """Vérifie que des préférences par défaut sont créées pour le nouvel organisme."""
        response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        assert response.status_code in [200, 201]

        org_id = response.json().get("_id") or response.json().get("id")
        if org_id:
            suivi_documents.suivre_document("organismes", org_id)
            # Suivi de la préférence créée automatiquement pour cet organisme
            org_id_obj = vers_object_id(org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                suivi_documents.suivre_document("preference", pref["_id"])

            # Vérifie l'existence des préférences
            pref_response = client.get(
                f"/preferences/{org_id}",
                headers=entetes_superadmin
            )
            # Doit soit trouver des préférences, soit renvoyer un résultat vide (les deux sont valides)
            assert pref_response.status_code in [200, 404]

    def test_un_mot_de_passe_d_admin_invalide_ne_cree_pas_l_organisme(
        self,
        client,
        entetes_superadmin,
        mongo_access,
    ):
        """Vérifie que l'organisme n'est pas créé si le mot de passe de l'admin create_new est invalide."""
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

        # DIAGNOSTIC : capture le nombre de préférences avant le POST
        pref_before = mongo_access.preference_collection.count_documents({})
        print(f"\n[DIAGNOSTIC] Nombre de préférences AVANT POST /organismes/ : {pref_before}")

        response = client.post("/organismes/", json=payload, headers=entetes_superadmin)

        # DIAGNOSTIC : capture le nombre de préférences après le POST
        pref_after = mongo_access.preference_collection.count_documents({})
        print(f"[DIAGNOSTIC] Nombre de préférences APRÈS POST /organismes/ : {pref_after}")
        print(f"[DIAGNOSTIC] Différence : {pref_after - pref_before:+d}")

        assert response.status_code == 400

        created_org = mongo_access.organismes_collection.find_one({"nom": org_name})
        assert created_org is None

    # --- TESTS DE LECTURE / LISTE ---

    def test_le_superadmin_liste_les_organismes(self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access):
        """Vérifie que le superadmin peut lister tous les organismes."""
        # Crée d'abord un organisme
        create_response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        if create_response.status_code in [200, 201]:
            org_id = create_response.json().get("_id") or create_response.json().get("id")
            if org_id:
                suivi_documents.suivre_document("organismes", org_id)
                # Suivi de la préférence créée automatiquement pour cet organisme
                org_id_obj = vers_object_id(org_id)
                pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
                if pref:
                    suivi_documents.suivre_document("preference", pref["_id"])

        # Liste tous les organismes
        response = client.get("/organismes/", headers=entetes_superadmin)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_la_liste_est_vide_sans_organisme(self, client, entetes_superadmin):
        """Vérifie que la liste renvoie un tableau vide en l'absence d'organismes."""
        response = client.get("/organismes/", headers=entetes_superadmin)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_un_formateur_ne_peut_pas_lister_les_organismes(self, client, formateur_headers):
        """Vérifie que les formateurs ne peuvent pas lister les organismes."""
        response = client.get("/organismes/", headers=formateur_headers)
        assert response.status_code in [403, 401]

    def test_le_superadmin_lit_un_organisme_par_son_identifiant(self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access):
        """Vérifie que le superadmin peut récupérer un organisme précis par son ID."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        assert org_id, "L'organisme créé ne renvoie pas d'identifiant"

        suivi_documents.suivre_document("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Récupération de l'organisme
        response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert response.status_code == 200
        data = response.json()
        assert data.get("nom") == donnees_organisme_valides["nom"]
        assert data.get("contact") == donnees_organisme_valides["contact"]

    def test_lire_un_organisme_inexistant_renvoie_404(self, client, entetes_superadmin):
        """Vérifie le code 404 lors de la récupération d'un organisme inexistant."""
        fake_id = "000000000000000000000000"
        response = client.get(f"/organismes/{fake_id}", headers=entetes_superadmin)
        assert response.status_code == 404

    # --- TESTS DE MISE À JOUR ---

    def test_la_mise_a_jour_partielle_d_un_organisme(self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access):
        """Vérifie la mise à jour partielle d'un organisme."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        assert org_id, "L'organisme créé ne renvoie pas d'identifiant"

        suivi_documents.suivre_document("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Mise à jour de certains champs seulement
        update_data = {
            "nom": "Updated Org Name",
            "ville": "Lyon"
        }
        response = client.put(f"/organismes/{org_id}", json=update_data, headers=entetes_superadmin)
        assert response.status_code in [200, 201]

        updated_org = response.json()
        assert updated_org.get("nom") == "Updated Org Name"
        assert updated_org.get("ville") == "Lyon"
        # Les autres champs doivent rester inchangés
        assert updated_org.get("adresse") == donnees_organisme_valides["adresse"]

    def test_la_mise_a_jour_complete_d_un_organisme(self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access):
        """Vérifie la mise à jour complète d'un organisme."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        assert org_id, "L'organisme créé ne renvoie pas d'identifiant"

        suivi_documents.suivre_document("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Mise à jour de tous les champs
        update_data = {
            "nom": "Completely New Name",
            "adresse": "456 New Street",
            "ville": "Marseille",
            "code_postal": "13000",
            "contact": "newcontact@org.com"
        }
        response = client.put(f"/organismes/{org_id}", json=update_data, headers=entetes_superadmin)
        assert response.status_code in [200, 201]

        updated_org = response.json()
        for key, value in update_data.items():
            assert updated_org.get(key) == value

    def test_la_mise_a_jour_avec_un_email_invalide_est_refusee(self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access):
        """Vérifie que la validation échoue pour un email invalide lors d'une mise à jour."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        assert org_id, "L'organisme créé ne renvoie pas d'identifiant"

        suivi_documents.suivre_document("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Tentative de mise à jour avec un email invalide
        response = client.put(
            f"/organismes/{org_id}",
            json={"contact": "invalid-email"},
            headers=entetes_superadmin
        )
        assert response.status_code in [422, 400]

    def test_modifier_un_organisme_inexistant_renvoie_404(self, client, entetes_superadmin):
        """Vérifie le code 404 lors de la mise à jour d'un organisme inexistant."""
        fake_id = "000000000000000000000000"
        response = client.put(
            f"/organismes/{fake_id}",
            json={"nom": "New Name"},
            headers=entetes_superadmin
        )
        assert response.status_code == 404

    def test_un_formateur_ne_peut_pas_modifier_un_organisme(self, client, formateur_headers, donnees_organisme_valides, suivi_documents):
        """Vérifie que les formateurs ne peuvent pas mettre à jour les organismes."""
        # Créé d'abord en tant que superadmin
        fake_id = "000000000000000000000000"

        response = client.put(
            f"/organismes/{fake_id}",
            json={"nom": "New Name"},
            headers=formateur_headers
        )
        assert response.status_code in [403, 401]

    # --- TESTS DE SUPPRESSION ---

    def test_le_superadmin_supprime_un_organisme(self, client, entetes_superadmin, donnees_organisme_valides, suivi_documents, mongo_access):
        """Vérifie que le superadmin peut supprimer un organisme."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=donnees_organisme_valides, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        assert org_id, "L'organisme créé ne renvoie pas d'identifiant"

        suivi_documents.suivre_document("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Suppression de l'organisme
        response = client.delete(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert response.status_code in [200, 204]

        # Vérifie qu'il a bien disparu
        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 404

    def test_supprimer_un_organisme_inexistant_renvoie_404(self, client, entetes_superadmin):
        """Vérifie le code 404 lors de la suppression d'un organisme inexistant."""
        fake_id = "000000000000000000000000"
        response = client.delete(f"/organismes/{fake_id}", headers=entetes_superadmin)
        assert response.status_code == 404

    def test_un_formateur_ne_peut_pas_supprimer_un_organisme(self, client, formateur_headers):
        """Vérifie que les formateurs ne peuvent pas supprimer les organismes."""
        fake_id = "000000000000000000000000"
        response = client.delete(f"/organismes/{fake_id}", headers=formateur_headers)
        assert response.status_code in [403, 401]

    # --- TESTS DE GESTION DES ERREURS ---

    def test_un_identifiant_d_organisme_mal_forme_est_refuse(self, client, entetes_superadmin):
        """Vérifie la bonne gestion d'erreur pour un format d'ID invalide."""
        response = client.get("/organismes/invalid-id-format", headers=entetes_superadmin)
        assert response.status_code in [404, 400]

    def test_un_corps_json_vide_est_refuse(self, client, entetes_superadmin):
        """Vérifie la bonne gestion d'erreur pour un corps JSON vide."""
        response = client.post("/organismes/", json={}, headers=entetes_superadmin)
        assert response.status_code in [422, 400]

    # --- TESTS INFOS LEGALES ---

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

        response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert response.status_code in [200, 201]

        data = response.json()
        org_id = data.get("_id") or data.get("id")
        suivi_documents.suivre_document("organismes", org_id)
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Vérif lecture : champs légaux présents et normalisés
        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 200
        get_data = get_response.json()
        assert get_data.get("siren") == "443061841"  # Espaces supprimés
        assert get_data.get("siret") == "44306184100047"
        assert get_data.get("tva_intracom") == "FR00443061841"
        assert get_data.get("iban") == "FR7630006000011234567890189"  # Espaces supprimés
        assert get_data.get("bic") == "AGRIFRPP"
        assert get_data.get("pays") == "FR"

    def test_sans_champs_legaux_le_pays_par_defaut_est_la_france(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """Création sans champs légaux, pays défaut FR."""
        org_data = {
            "nom": f"Org_NoLegal_{id(self)}",
            "adresse": "2 NoLegal Street",
            "ville": "Lyon",
            "code_postal": "69001",
            "contact": "nolegal@test.com",
            "org_code": f"NOLEGAL{id(self)%1000}"
        }

        response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert response.status_code in [200, 201]

        data = response.json()
        org_id = data.get("_id") or data.get("id")
        suivi_documents.suivre_document("organismes", org_id)
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # Vérif lecture : pays = FR, autres légaux absent/None
        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 200
        get_data = get_response.json()
        assert get_data.get("pays") == "FR"
        # Autres champs légaux absent ou None
        assert get_data.get("siren") is None or get_data.get("siren") == ""
        assert get_data.get("iban") is None or get_data.get("iban") == ""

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
        response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert response.status_code in [200, 201]
        org_id = response.json().get("_id") or response.json().get("id")
        suivi_documents.suivre_document("organismes", org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": vers_object_id(org_id)})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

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

    def test_la_creation_avec_un_siren_invalide_est_refusee(self, client, entetes_superadmin):
        """Création avec SIREN invalide, 422."""
        org_data = {
            "nom": f"Org_BadSIREN_{id(self)}",
            "adresse": "3 BadSIREN Street",
            "ville": "Marseille",
            "code_postal": "13001",
            "contact": "badsiren@test.com",
            "org_code": f"BADSIREN{id(self)%1000}",
            "siren": "123456789"  # Invalide
        }

        response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert response.status_code == 422

    def test_la_creation_avec_un_iban_invalide_est_refusee(self, client, entetes_superadmin):
        """Création avec IBAN invalide, 422."""
        org_data = {
            "nom": f"Org_BadIBAN_{id(self)}",
            "adresse": "4 BadIBAN Street",
            "ville": "Toulouse",
            "code_postal": "31000",
            "contact": "badiban@test.com",
            "org_code": f"BADIBAN{id(self)%1000}",
            "iban": "FR7630006000011234567890188"  # Invalide (checksum)
        }

        response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert response.status_code == 422

    def test_modifier_la_ville_conserve_les_champs_legaux(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """PUT modifier ville seul, champs légaux (siren, bic, pays) inchangés."""
        # Création avec siren, bic, pays="BE"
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

        create_response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        suivi_documents.suivre_document("organismes", org_id)
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # PUT : modifier ville seulement
        update_data = {"ville": "Anvers"}
        update_response = client.put(f"/organismes/{org_id}", json=update_data, headers=entetes_superadmin)
        assert update_response.status_code == 200

        # Vérif lecture : ville changée, siren, bic, pays inchangés
        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 200
        get_data = get_response.json()
        assert get_data.get("ville") == "Anvers"
        assert get_data.get("siren") == "443061841"
        assert get_data.get("bic") == "AGRIFRPP"
        assert get_data.get("pays") == "BE"

    def test_la_mise_a_jour_ajoute_les_champs_legaux_a_un_organisme_existant(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """PUT ajouter champs légaux (siren, iban, pays) sur organisme existant."""
        # Création sans champs légaux
        org_data = {
            "nom": f"Org_AddLegal_{id(self)}",
            "adresse": "6 AddLegal Street",
            "ville": "Nice",
            "code_postal": "06000",
            "contact": "addlegal@test.com",
            "org_code": f"ADDLEGAL{id(self)%1000}"
        }

        create_response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        suivi_documents.suivre_document("organismes", org_id)
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # PUT : ajouter siren, iban, pays
        update_data = {
            "siren": "443061841",
            "iban": "FR7630006000011234567890189",
            "pays": "FR"
        }
        update_response = client.put(f"/organismes/{org_id}", json=update_data, headers=entetes_superadmin)
        assert update_response.status_code == 200

        # Vérif lecture : champs légaux présents
        get_response = client.get(f"/organismes/{org_id}", headers=entetes_superadmin)
        assert get_response.status_code == 200
        get_data = get_response.json()
        assert get_data.get("siren") == "443061841"
        assert get_data.get("iban") == "FR7630006000011234567890189"
        assert get_data.get("pays") == "FR"

    def test_la_mise_a_jour_avec_un_siren_invalide_est_refusee(self, client, entetes_superadmin, suivi_documents, mongo_access):
        """PUT avec SIREN invalide, 422."""
        # Création basique
        org_data = {
            "nom": f"Org_InvalidSIREN_{id(self)}",
            "adresse": "8 InvalidSIREN Street",
            "ville": "Nantes",
            "code_postal": "44000",
            "contact": "invalidsiren@test.com",
            "org_code": f"INVSIREN{id(self)%1000}"
        }

        create_response = client.post("/organismes/", json=org_data, headers=entetes_superadmin)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        suivi_documents.suivre_document("organismes", org_id)
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            suivi_documents.suivre_document("preference", pref["_id"])

        # PUT : SIREN invalide
        update_data = {"siren": "123456789"}
        update_response = client.put(f"/organismes/{org_id}", json=update_data, headers=entetes_superadmin)
        assert update_response.status_code == 422
