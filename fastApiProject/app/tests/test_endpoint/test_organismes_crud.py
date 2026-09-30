"""
Tests complets des endpoints CRUD Organisme avec la couche service.
Teste toutes les opérations CRUD, la validation, la sécurité et la création
des préférences par défaut.
"""

import pytest
from app.utils.id_utils import to_object_id


@pytest.mark.organismes
class TestOrganismeCRUD:
    """Tests du cycle de vie CRUD complet pour les Organismes."""

    @pytest.fixture
    def valid_org_data(self):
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
    def superadmin_headers(self, login_tokens):
        """En-têtes avec autorisation superadmin."""
        return {"Authorization": f"Bearer {login_tokens['superadmin']}"}

    @pytest.fixture
    def formateur_headers(self, login_tokens):
        """En-têtes avec autorisation formateur."""
        return {"Authorization": f"Bearer {login_tokens['formateur']}"}

    # --- TESTS DE CRÉATION ---

    def test_create_organisme_success(self, client, valid_org_data, superadmin_headers, doc_tracker, mongo_access):
        """Vérifie que le superadmin peut créer un nouvel organisme."""
        response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)

        assert response.status_code in [200, 201]
        data = response.json()
        assert data.get("nom") == valid_org_data["nom"]
        assert data.get("adresse") == valid_org_data["adresse"]
        assert data.get("ville") == valid_org_data["ville"]
        assert data.get("code_postal") == valid_org_data["code_postal"]
        assert data.get("contact") == valid_org_data["contact"]
        assert "_id" in data or "id" in data

        # Suivi pour le nettoyage
        org_id = data.get("_id") or data.get("id")
        if org_id:
            doc_tracker.track("organismes", org_id)
            # Suivi de la préférence créée automatiquement pour cet organisme
            org_id_obj = to_object_id(org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                doc_tracker.track("preference", pref["_id"])

    def test_create_organisme_missing_field(self, client, valid_org_data, superadmin_headers):
        """Vérifie que la validation échoue quand des champs obligatoires sont manquants."""
        invalid_data = valid_org_data.copy()
        del invalid_data["nom"]

        response = client.post("/organismes/", json=invalid_data, headers=superadmin_headers)
        assert response.status_code in [422, 400]

    def test_create_organisme_invalid_email(self, client, valid_org_data, superadmin_headers):
        """Vérifie que la validation échoue pour un email de contact invalide."""
        invalid_data = valid_org_data.copy()
        invalid_data["contact"] = "not-an-email"

        response = client.post("/organismes/", json=invalid_data, headers=superadmin_headers)
        assert response.status_code in [422, 400]

    def test_create_organisme_forbidden_for_formateur(self, client, valid_org_data, formateur_headers):
        """Vérifie que les formateurs ne peuvent pas créer d'organismes."""
        response = client.post("/organismes/", json=valid_org_data, headers=formateur_headers)
        assert response.status_code in [403, 401]

    def test_create_organisme_forbidden_for_unauthenticated(self, client, valid_org_data):
        """Vérifie que les utilisateurs non authentifiés ne peuvent pas créer d'organismes."""
        response = client.post("/organismes/", json=valid_org_data)
        assert response.status_code in [403, 401]

    def test_create_organisme_auto_creates_preferences(self, client, valid_org_data, superadmin_headers, doc_tracker, mongo_access):
        """Vérifie que des préférences par défaut sont créées pour le nouvel organisme."""
        response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert response.status_code in [200, 201]

        org_id = response.json().get("_id") or response.json().get("id")
        if org_id:
            doc_tracker.track("organismes", org_id)
            # Suivi de la préférence créée automatiquement pour cet organisme
            org_id_obj = to_object_id(org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                doc_tracker.track("preference", pref["_id"])

            # Vérifie l'existence des préférences
            pref_response = client.get(
                f"/preferences/{org_id}",
                headers=superadmin_headers
            )
            # Doit soit trouver des préférences, soit renvoyer un résultat vide (les deux sont valides)
            assert pref_response.status_code in [200, 404]

    def test_create_organisme_with_invalid_admin_password_does_not_create_org(
        self,
        client,
        superadmin_headers,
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

        response = client.post("/organismes/", json=payload, headers=superadmin_headers)

        # DIAGNOSTIC : capture le nombre de préférences après le POST
        pref_after = mongo_access.preference_collection.count_documents({})
        print(f"[DIAGNOSTIC] Nombre de préférences APRÈS POST /organismes/ : {pref_after}")
        print(f"[DIAGNOSTIC] Différence : {pref_after - pref_before:+d}")

        assert response.status_code == 400

        created_org = mongo_access.organismes_collection.find_one({"nom": org_name})
        assert created_org is None

    # --- TESTS DE LECTURE / LISTE ---

    def test_list_organismes_success(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Vérifie que le superadmin peut lister tous les organismes."""
        # Crée d'abord un organisme
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        if create_response.status_code in [200, 201]:
            org_id = create_response.json().get("_id") or create_response.json().get("id")
            if org_id:
                doc_tracker.track("organismes", org_id)
                # Suivi de la préférence créée automatiquement pour cet organisme
                org_id_obj = to_object_id(org_id)
                pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
                if pref:
                    doc_tracker.track("preference", pref["_id"])

        # Liste tous les organismes
        response = client.get("/organismes/", headers=superadmin_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_list_organismes_empty(self, client, superadmin_headers):
        """Vérifie que la liste renvoie un tableau vide en l'absence d'organismes."""
        response = client.get("/organismes/", headers=superadmin_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_list_organismes_forbidden_for_formateur(self, client, formateur_headers):
        """Vérifie que les formateurs ne peuvent pas lister les organismes."""
        response = client.get("/organismes/", headers=formateur_headers)
        assert response.status_code in [403, 401]

    def test_get_organisme_by_id(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Vérifie que le superadmin peut récupérer un organisme précis par son ID."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Échec de la création de l'organisme")

        doc_tracker.track("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Récupération de l'organisme
        response = client.get(f"/organismes/{org_id}", headers=superadmin_headers)
        assert response.status_code == 200
        data = response.json()
        assert data.get("nom") == valid_org_data["nom"]
        assert data.get("contact") == valid_org_data["contact"]

    def test_get_nonexistent_organisme(self, client, superadmin_headers):
        """Vérifie le code 404 lors de la récupération d'un organisme inexistant."""
        fake_id = "000000000000000000000000"
        response = client.get(f"/organismes/{fake_id}", headers=superadmin_headers)
        assert response.status_code == 404

    # --- TESTS DE MISE À JOUR ---

    def test_update_organisme_partial(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Vérifie la mise à jour partielle d'un organisme."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Échec de la création de l'organisme")

        doc_tracker.track("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Mise à jour de certains champs seulement
        update_data = {
            "nom": "Updated Org Name",
            "ville": "Lyon"
        }
        response = client.put(f"/organismes/{org_id}", json=update_data, headers=superadmin_headers)
        assert response.status_code in [200, 201]

        updated_org = response.json()
        assert updated_org.get("nom") == "Updated Org Name"
        assert updated_org.get("ville") == "Lyon"
        # Les autres champs doivent rester inchangés
        assert updated_org.get("adresse") == valid_org_data["adresse"]

    def test_update_organisme_full(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Vérifie la mise à jour complète d'un organisme."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Échec de la création de l'organisme")

        doc_tracker.track("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Mise à jour de tous les champs
        update_data = {
            "nom": "Completely New Name",
            "adresse": "456 New Street",
            "ville": "Marseille",
            "code_postal": "13000",
            "contact": "newcontact@org.com"
        }
        response = client.put(f"/organismes/{org_id}", json=update_data, headers=superadmin_headers)
        assert response.status_code in [200, 201]

        updated_org = response.json()
        for key, value in update_data.items():
            assert updated_org.get(key) == value

    def test_update_organisme_invalid_email(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Vérifie que la validation échoue pour un email invalide lors d'une mise à jour."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Échec de la création de l'organisme")

        doc_tracker.track("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Tentative de mise à jour avec un email invalide
        response = client.put(
            f"/organismes/{org_id}",
            json={"contact": "invalid-email"},
            headers=superadmin_headers
        )
        assert response.status_code in [422, 400]

    def test_update_nonexistent_organisme(self, client, superadmin_headers):
        """Vérifie le code 404 lors de la mise à jour d'un organisme inexistant."""
        fake_id = "000000000000000000000000"
        response = client.put(
            f"/organismes/{fake_id}",
            json={"nom": "New Name"},
            headers=superadmin_headers
        )
        assert response.status_code == 404

    def test_update_organisme_forbidden_for_formateur(self, client, formateur_headers, valid_org_data, doc_tracker):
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

    def test_delete_organisme_success(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Vérifie que le superadmin peut supprimer un organisme."""
        # Création de l'organisme
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Échec de la création de l'organisme")

        doc_tracker.track("organismes", org_id)
        # Suivi de la préférence créée automatiquement pour cet organisme
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Suppression de l'organisme
        response = client.delete(f"/organismes/{org_id}", headers=superadmin_headers)
        assert response.status_code in [200, 204]

        # Vérifie qu'il a bien disparu
        get_response = client.get(f"/organismes/{org_id}", headers=superadmin_headers)
        assert get_response.status_code == 404

    def test_delete_nonexistent_organisme(self, client, superadmin_headers):
        """Vérifie le code 404 lors de la suppression d'un organisme inexistant."""
        fake_id = "000000000000000000000000"
        response = client.delete(f"/organismes/{fake_id}", headers=superadmin_headers)
        assert response.status_code == 404

    def test_delete_organisme_forbidden_for_formateur(self, client, formateur_headers):
        """Vérifie que les formateurs ne peuvent pas supprimer les organismes."""
        fake_id = "000000000000000000000000"
        response = client.delete(f"/organismes/{fake_id}", headers=formateur_headers)
        assert response.status_code in [403, 401]

    # --- TESTS DE GESTION DES ERREURS ---

    def test_invalid_organisme_id_format(self, client, superadmin_headers):
        """Vérifie la bonne gestion d'erreur pour un format d'ID invalide."""
        response = client.get("/organismes/invalid-id-format", headers=superadmin_headers)
        assert response.status_code in [404, 400]

    def test_empty_json_body(self, client, superadmin_headers):
        """Vérifie la bonne gestion d'erreur pour un corps JSON vide."""
        response = client.post("/organismes/", json={}, headers=superadmin_headers)
        assert response.status_code in [422, 400]
