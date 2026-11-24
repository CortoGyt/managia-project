"""Tests des endpoints de gestion des utilisateurs : création, droits, lecture par email, modification,
suppression, validation de l'email, SuperAdmin sans organisme."""

from datetime import datetime

import pytest
from app.tests.conftest import ID_ORG_TEST


@pytest.mark.users
class TestCycleDeVieDesUtilisateurs:
    """Tests complets pour la création des utilisateurs, le RBAC et le nettoyage."""

    def test_superadmin_cree_un_utilisateur(self, client, tokens_de_connexion, suivi_documents):
        """Test qu'un Superadmin peut créer un nouvel utilisateur."""
        # Debug : affiche tokens_de_connexion pour vérifier le bon mapping
        print("LOGIN TOKENS :", tokens_de_connexion)
        assert 'superadmin' in tokens_de_connexion, "Jeton superadmin manquant dans la fixture tokens_de_connexion"
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        unique_email = f"test_user_{int(datetime.now().timestamp())}@example.com"

        user_data = {
            "email": unique_email,
            "nom": "Test",
            "prenom": "User",
            "hashed_password": "SecurePassword123!",
            "roles": ["Formé"],
            "organism_id": str(ID_ORG_TEST)
        }

        response = client.post("/users/management/create", json=user_data, headers=headers)

        assert response.status_code in [200, 201]
        data = response.json()

        # Suivi de l'ID pour le nettoyage automatique
        user_id = data.get("id") or data.get("_id")
        suivi_documents.suivre_document("utilisateurs", user_id)
        assert data["email"] == unique_email

    def test_eleves_et_formateurs_ne_peuvent_pas_creer_d_utilisateur(self, client, tokens_de_connexion):
        """Vérifie que les Élèves et les Formateurs ne peuvent pas créer d'utilisateurs."""
        user_data = {"email": "illegal@example.com", "nom": "Test", "prenom": "User", "roles": ["Admin"]}

        for role in ["student", "formateur"]:
            headers = {"Authorization": f"Bearer {tokens_de_connexion[role]}"}
            response = client.post("/users/management/create", json=user_data, headers=headers)
            # Attendu : Forbidden (403) ou Unauthorized (401)
            assert response.status_code in [400, 401, 403], f"Le rôle {role} ne devrait pas pouvoir créer d'utilisateurs"

    def test_lecture_d_un_utilisateur_par_email(self, client, tokens_de_connexion, identifiants_superadmin):
        """Vérifie qu'on peut récupérer le profil d'un utilisateur précis."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        email = identifiants_superadmin["email"]

        response = client.get(f"/users/management/user/{email}", headers=headers)
        assert response.status_code == 200
        assert response.json()["email"] == email

    def test_modification_des_roles_d_un_utilisateur(self, client, tokens_de_connexion, suivi_documents):
        """Test de mise à jour des rôles utilisateur sur un utilisateur de test isolé."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        create_email = f"update_me_{int(datetime.now().timestamp())}@example.com"
        create_payload = {
            "email": create_email,
            "nom": "Test",
            "prenom": "Update",
            "hashed_password": "SecurePassword123!",
            "roles": ["Formé"],
            "organism_id": str(ID_ORG_TEST)
        }
        create_resp = client.post("/users/management/create", json=create_payload, headers=headers)
        assert create_resp.status_code in [200, 201], f"Attendu 200/201, obtenu {create_resp.status_code} : {create_resp.text}"
        created = create_resp.json()
        created_id = created.get("id") or created.get("_id")
        if created_id:
            suivi_documents.suivre_document("utilisateurs", created_id)

        update_payload = {"roles": ["Admin", "Formateur"]}
        response = client.put(f"/users/management/update/{create_email}", json=update_payload, headers=headers)

        # Certaines API renvoient 204 No Content lors d'une mise à jour, d'autres 200 OK avec l'objet
        assert response.status_code in [200, 204]

    def test_superadmin_cree_puis_supprime_un_utilisateur(self, client, tokens_de_connexion, suivi_documents):
        """Crée un utilisateur en tant que superadmin, puis le supprime."""
        # Debug : affiche tokens_de_connexion et vérifie la présence du jeton superadmin
        print("LOGIN TOKENS (supprimer_utilisateur) :", tokens_de_connexion)
        assert 'superadmin' in tokens_de_connexion, "Jeton superadmin manquant dans la fixture tokens_de_connexion"
        superadmin_token = tokens_de_connexion['superadmin']
        print("UTILISATION DU JETON SUPERADMIN :", superadmin_token)
        headers = {
            "Authorization": f"Bearer {superadmin_token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
        # 1. Création d'un utilisateur
        unique_email = f"delete_me_{int(datetime.now().timestamp())}@example.com"
        user_data = {
            "email": unique_email,
            "nom": "Test",
            "prenom": "Delete",
            "hashed_password": "SecurePassword123!",
            "roles": ["Formé"],
            "organism_id": str(ID_ORG_TEST)
        }
        create_resp = client.post("/users/management/create", json=user_data, headers=headers)
        print("STATUT DE LA RÉPONSE DE CRÉATION D'UTILISATEUR :", create_resp.status_code)
        print("CORPS DE LA RÉPONSE DE CRÉATION D'UTILISATEUR :", create_resp.text)
        assert create_resp.status_code in [200, 201], f"Attendu 200/201, obtenu {create_resp.status_code} avec le corps : {create_resp.text}"
        data = create_resp.json()
        user_id = data.get("id") or data.get("_id")
        suivi_documents.suivre_document("utilisateurs", user_id)
        # 2. Suppression de l'utilisateur
        response = client.delete(f"/users/management/delete/{unique_email}", headers=headers)
        assert response.status_code in [200, 204]
        # 3. Vérification du 404
        verify = client.get(f"/users/management/user/{unique_email}", headers=headers)
        assert verify.status_code == 404

    def test_creation_refusee_si_l_email_est_invalide(self, client, tokens_de_connexion):
        """Test de la validation Pydantic sur le format d'email."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        bad_data = {"email": "not-an-email", "nom": "Test", "prenom": "User", "roles": ["Formé"]}

        response = client.post("/users/management/create", json=bad_data, headers=headers)
        assert response.status_code == 422

    def test_creation_d_un_superadmin_sans_organisme(self, client, tokens_de_connexion, suivi_documents):
        """Les utilisateurs SuperAdmin doivent pouvoir être créés sans organisme."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        unique_email = f"superadmin_{int(datetime.now().timestamp())}@example.com"

        user_data = {
            "email": unique_email,
            "nom": "Test",
            "prenom": "SuperAdmin",
            "hashed_password": "SecurePassword123!",
            "roles": ["SuperAdmin"],
        }

        response = client.post("/users/register", json=user_data, headers=headers)
        assert response.status_code in [200, 201]
        data = response.json()
        assert data["email"] == unique_email
        assert data.get("organism_id") is None

        user_id = data.get("id") or data.get("_id")
        if user_id:
            suivi_documents.suivre_document("utilisateurs", user_id)

    def test_superadmin_cree_un_non_superadmin_sans_organisme(self, client, tokens_de_connexion, suivi_documents):
        """Pour un SuperAdmin, l'organisme est facultatif à la création d'un utilisateur non SuperAdmin."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        user_data = {
            "email": f"missing_org_{int(datetime.now().timestamp())}@example.com",
            "nom": "Test",
            "prenom": "MissingOrg",
            "hashed_password": "SecurePassword123!",
            "roles": ["Formé"],
        }

        response = client.post("/users/management/create", json=user_data, headers=headers)
        assert response.status_code in [200, 201]
        data = response.json()
        user_id = data.get("id") or data.get("_id")
        if user_id:
            suivi_documents.suivre_document("utilisateurs", user_id)
        assert data.get("organism_id") is None
