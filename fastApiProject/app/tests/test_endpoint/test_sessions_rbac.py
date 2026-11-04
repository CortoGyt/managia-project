"""Tests des droits sur les sessions selon le rôle : création, modification et suppression pour le
SuperAdmin, l'Admin et le Formateur."""

from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


@pytest.mark.sessions
class TestRespectDesDroitsSurLesSessions:
    """Tests de l'application du RBAC sur les opérations CRUD de sessions (cas 403 Forbidden)."""

    def test_formateur_ne_peut_pas_creer_de_session_directement(self, client, login_tokens, mongo_access):
        """Vérifie que le Formateur est rejeté s'il tente de créer une session directement (doit utiliser le clonage de modèle)."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "Direct Create Attempt",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # ATTENDU : 403 Forbidden (le Formateur doit utiliser le clonage de modèle)
        assert response.status_code == 403
        assert "cloner" in response.json()["detail"].lower()

    def test_admin_cree_ses_sessions_uniquement_dans_son_organisme(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que l'Admin est contraint de créer des sessions uniquement dans son propre organisme."""
        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        admin_user = mongo_access.users_db.find_one({"email": "test.admin@test.com"})
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})

        admin_org_id = str(admin_user["organism_id"]) if admin_user else str(ID_ORG_TEST)
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "Admin Create Test",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),  # Le client envoie l'ID de l'organisme
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # ATTENDU : 201 Created (succès, mais contraint à l'organisme de l'admin)
        assert response.status_code == 201
        data = response.json()
        session_id = data.get("id") or data.get("_id")
        doc_tracker.track("sessions", session_id)

        # VÉRIFICATION : la session a été créée dans l'organisme de l'admin (pas celui demandé)
        assert data["organization_id"] == admin_org_id

    def test_admin_ne_peut_pas_modifier_une_session_d_un_autre_organisme(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que l'Admin ne peut pas mettre à jour des sessions d'un autre organisme."""
        # Préparation : création d'une session dans un organisme DIFFÉRENT via le SuperAdmin
        # Utilise un faux ID d'organisme qui n'est pas celui de l'admin
        fake_other_org_id = str(ObjectId())

        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Insertion directe en base : depuis le contrôle de cohérence d'organisme, l'API refuse (400) une
        # session dont le groupe/formateur n'appartient pas à l'organisme demandé, même pour le SuperAdmin.
        # Ce test ne vérifie que l'accès de l'Admin à une session d'un AUTRE organisme : on prépare donc
        # la donnée directement.
        inserted = mongo_access.sessions_collection.insert_one({
            "session_name": "Cross-Org Test",
            "start_time": start,
            "end_time": end,
            "formateur_id": formateur_id,
            "formateur_name": "Formateur Test",
            "organization_id": fake_other_org_id,
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": [],
            "status": "En cours",
            "created_at": start,
            "updated_at": start,
        })
        session_id = str(inserted.inserted_id)
        doc_tracker.track("sessions", session_id)

        # Tentative de mise à jour en tant qu'admin d'un autre organisme
        admin_headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        update_response = client.put(f"/sessions/update/{session_id}", json={
            "description": "Hacked"
        }, headers=admin_headers)

        # ATTENDU : 403 Forbidden (l'Admin ne peut pas accéder aux sessions d'autres organismes)
        assert update_response.status_code == 403
        assert "propre organisme" in update_response.json()["detail"]

    def test_admin_ne_peut_pas_supprimer_une_session_d_un_autre_organisme(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que l'Admin ne peut pas supprimer des sessions d'un autre organisme."""
        # Préparation : création d'une session dans un organisme DIFFÉRENT via le SuperAdmin
        # Utilise un faux ID d'organisme qui n'est pas celui de l'admin
        fake_other_org_id = str(ObjectId())

        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Insertion directe en base : depuis le contrôle de cohérence d'organisme, l'API refuse (400) une
        # session dont le groupe/formateur n'appartient pas à l'organisme demandé, même pour le SuperAdmin.
        # Ce test ne vérifie que l'accès de l'Admin à une session d'un AUTRE organisme : on prépare donc
        # la donnée directement.
        inserted = mongo_access.sessions_collection.insert_one({
            "session_name": "Delete Cross-Org Test",
            "start_time": start,
            "end_time": end,
            "formateur_id": formateur_id,
            "formateur_name": "Formateur Test",
            "organization_id": fake_other_org_id,
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": [],
            "status": "En cours",
            "created_at": start,
            "updated_at": start,
        })
        session_id = str(inserted.inserted_id)
        doc_tracker.track("sessions", session_id)

        # Tentative de suppression en tant qu'admin d'un autre organisme
        admin_headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        delete_response = client.delete(f"/sessions/delete/{session_id}", headers=admin_headers)

        # ATTENDU : 403 Forbidden
        assert delete_response.status_code == 403
        assert "propre organisme" in delete_response.json()["detail"]

    def test_formateur_ne_peut_pas_modifier_la_session_d_un_autre_formateur(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que le Formateur ne peut pas mettre à jour les sessions assignées à un autre formateur."""
        # Préparation : création d'une session en tant que superadmin, assignée au formateur A
        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "Formateur A Session",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=superadmin_headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Tentative de mise à jour en tant que formateur2 (non assigné à cette session)
        formateur2_headers = {"Authorization": f"Bearer {login_tokens.get('formateur2', login_tokens['formateur'])}"}

        # Si formateur2 existe, il devrait recevoir un 403. Sinon, on ignore le test.
        if login_tokens.get('formateur2'):
            update_response = client.put(f"/sessions/update/{session_id}", json={
                "description": "Hacked by formateur2"
            }, headers=formateur2_headers)

            # ATTENDU : 403 Forbidden
            assert update_response.status_code == 403
            assert "propres sessions" in update_response.json()["detail"]

    def test_formateur_ne_peut_pas_supprimer_la_session_d_un_autre_formateur(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que le Formateur ne peut pas supprimer les sessions assignées à un autre formateur."""
        # Préparation : création d'une session en tant que superadmin, assignée au formateur A
        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "Delete Formateur Session",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=superadmin_headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Tentative de suppression en tant que formateur2
        formateur2_headers = {"Authorization": f"Bearer {login_tokens.get('formateur2', login_tokens['formateur'])}"}

        if login_tokens.get('formateur2'):
            delete_response = client.delete(f"/sessions/delete/{session_id}", headers=formateur2_headers)

            # ATTENDU : 403 Forbidden
            assert delete_response.status_code == 403
            assert "propres sessions" in delete_response.json()["detail"]

    def test_superadmin_cree_une_session_dans_n_importe_quel_organisme(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que le SuperAdmin peut créer des sessions dans n'importe quel organisme, sans restriction."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "SuperAdmin Create",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # ATTENDU : 201 Created (aucune restriction de cloisonnement par organisme)
        assert response.status_code == 201
        session_id = response.json().get("id") or response.json().get("_id")
        doc_tracker.track("sessions", session_id)
        assert response.json()["organization_id"] == str(ID_ORG_TEST)

    def test_superadmin_modifie_une_session_de_n_importe_quel_organisme(self, client, login_tokens, mongo_access, doc_tracker):
        """Vérifie que le SuperAdmin peut mettre à jour les sessions de n'importe quel organisme, sans restriction."""
        # Préparation : création d'une session en tant que superadmin
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "SuperAdmin Update Test",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Mise à jour en tant que superadmin (doit réussir sans restriction de cloisonnement)
        update_response = client.put(f"/sessions/update/{session_id}", json={
            "description": "Updated by SuperAdmin"
        }, headers=headers)

        assert update_response.status_code == 200
        assert update_response.json()["description"] == "Updated by SuperAdmin"
