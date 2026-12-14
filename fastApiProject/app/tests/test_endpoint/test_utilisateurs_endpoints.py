"""Tests des endpoints de gestion des utilisateurs : cycle création-lecture-modification-suppression,
droits de création, validation de l'email, SuperAdmin sans organisme."""

import uuid

import pytest
from app.tests.conftest import ID_ORG_TEST


def _email_unique(prefixe):
    return f"{prefixe}_{uuid.uuid4().hex[:12]}@example.com"


@pytest.mark.users
class TestCycleDeVieDesUtilisateurs:
    """Tests de la gestion des utilisateurs : cycle de vie, droits et validations."""

    def test_cycle_creation_lecture_modification_suppression(self, client, tokens_de_connexion, suivi_documents):
        """Le SuperAdmin crée un utilisateur, le relit, modifie ses rôles, le supprime ; il est ensuite introuvable."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        email = _email_unique("cycle")

        # 1. Création
        create_resp = client.post("/users/management/create", json={
            "email": email,
            "nom": "Test",
            "prenom": "Cycle",
            "roles": ["Formé"],
            "organism_id": str(ID_ORG_TEST)
        }, headers=headers)
        assert create_resp.status_code == 201, create_resp.text
        data = create_resp.json()
        suivi_documents.suivre_document("utilisateurs", data.get("id") or data.get("_id"))
        assert data["email"] == email

        # 2. Lecture par email
        get_resp = client.get(f"/users/management/user/{email}", headers=headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["email"] == email

        # 3. Modification des rôles (vers Formateur : un Admin devenu seul administrateur de
        # l'organisme ne pourrait plus être supprimé)
        update_resp = client.put(
            f"/users/management/update/{email}", json={"roles": ["Formateur"]}, headers=headers
        )
        assert update_resp.status_code == 200, update_resp.text
        assert update_resp.json()["roles"] == ["Formateur"]

        # 4. Suppression, puis utilisateur introuvable
        delete_resp = client.delete(f"/users/management/delete/{email}", headers=headers)
        assert delete_resp.status_code == 200, delete_resp.text
        assert client.get(f"/users/management/user/{email}", headers=headers).status_code == 404

    def test_eleves_et_formateurs_ne_peuvent_pas_creer_d_utilisateur(self, client, tokens_de_connexion):
        """Un Formé ou un Formateur ne peut pas créer un Admin (403)."""
        user_data = {"email": "illegal@example.com", "nom": "Test", "prenom": "User", "roles": ["Admin"]}

        for role in ["student", "formateur"]:
            headers = {"Authorization": f"Bearer {tokens_de_connexion[role]}"}
            response = client.post("/users/management/create", json=user_data, headers=headers)
            assert response.status_code == 403, f"Le rôle {role} ne devrait pas pouvoir créer d'utilisateurs"

    def test_creation_refusee_si_l_email_est_invalide(self, client, tokens_de_connexion):
        """Test de la validation Pydantic sur le format d'email."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        bad_data = {"email": "not-an-email", "nom": "Test", "prenom": "User", "roles": ["Formé"]}

        response = client.post("/users/management/create", json=bad_data, headers=headers)
        assert response.status_code == 422

    def test_creation_d_un_superadmin_sans_organisme(self, client, tokens_de_connexion, suivi_documents):
        """Les utilisateurs SuperAdmin doivent pouvoir être créés sans organisme."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        email = _email_unique("superadmin")

        response = client.post("/users/register", json={
            "email": email,
            "nom": "Test",
            "prenom": "SuperAdmin",
            "roles": ["SuperAdmin"],
        }, headers=headers)
        # La route déclare 201 mais renvoie une JSONResponse sans statut, donc 200
        assert response.status_code == 200, response.text
        data = response.json()
        suivi_documents.suivre_document("utilisateurs", data.get("id") or data.get("_id"))
        assert data["email"] == email
        assert data.get("organism_id") is None

    def test_superadmin_ne_cree_pas_un_non_superadmin_sans_organisme(self, client, tokens_de_connexion):
        """Un compte non SuperAdmin a toujours un organisme : sans organisme, la création est refusée (400)."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        user_data = {
            "email": _email_unique("missing_org"),
            "nom": "Test",
            "prenom": "MissingOrg",
            "roles": ["Formé"],
        }

        response = client.post("/users/management/create", json=user_data, headers=headers)
        assert response.status_code == 400, response.text
        assert "organisme est obligatoire" in response.json()["detail"]
