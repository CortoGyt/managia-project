"""Tests des endpoints d'authentification : connexion, déconnexion, route protégée, limitation de débit."""

import os

import pytest
from app.core.security import hacher_mot_de_passe


@pytest.mark.auth
class TestConnexionEtDeconnexion:
    """Tests des endpoints /login, alignés sur le conftest localisé."""

    def test_connexion_reussie_avec_des_identifiants_valides(self, client, identifiants_superadmin):
        """Test de connexion réussie avec des identifiants valides (issus de la fixture localisée)."""
        response = client.post(
            "/auth/token",
            data={
                "username": identifiants_superadmin["email"],
                "password": identifiants_superadmin["password"]
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"].lower() == "bearer"

    def test_connexion_refusee_avec_un_mauvais_mot_de_passe(self, client, identifiants_superadmin):
        """Test d'échec de connexion avec un mot de passe incorrect."""
        response = client.post(
            "/auth/token",
            data={
                "username": identifiants_superadmin["email"],
                "password": "WrongPassword123!"
            }
        )
        assert response.status_code == 401

    def test_connexion_refusee_pour_un_email_inexistant(self, client):
        """Test d'échec de connexion avec un email inexistant."""
        response = client.post(
            "/auth/token",
            data={
                "username": "nonexistent@test.com",
                "password": "testtest"
            }
        )
        assert response.status_code == 401

    def test_connexion_refusee_pour_un_compte_non_configure(self, client, mongo_access, suivi_documents):
        """
        Test d'échec de connexion pour un compte utilisateur non configuré.
        CORRECTIF : utilise hacher_mot_de_passe() pour éviter la ValueError 'Invalid Salt'.
        Garantit que l'utilisateur de test est suivi pour le nettoyage.
        """
        email = "unconfigured@test.com"
        user_data = {
            "email": email,
            "nom": "Test",
            "prenom": "Unconfigured",
            "matricule": "TEST-UNCFG-001",
            "hashed_password": hacher_mot_de_passe("any_password"),
            "is_active": True,
            "is_configured": False,
            "roles": ["Admin"]
        }
        # Insère/remplace l'utilisateur et le suit pour le nettoyage
        mongo_access.utilisateurs_collection.replace_one({"email": email}, user_data, upsert=True)
        db_user = mongo_access.utilisateurs_collection.find_one({"email": email})
        suivi_documents.suivre_document("utilisateurs", db_user["_id"])
        response = client.post("/auth/token", data={"username": email, "password": "any_password"})
        assert response.status_code in [400, 401]

    def test_deconnexion_efface_le_cookie(self, client, tokens_de_connexion):
        """Test que l'endpoint de déconnexion efface l'authentification."""
        token = tokens_de_connexion.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/auth/logout", headers=headers)

        assert response.status_code == 200
        assert "réussie" in response.json()["message"].lower()

    def test_logout_en_get_est_refuse(self, client, tokens_de_connexion):
        """La déconnexion modifie l'état : un GET (lien ou image d'un autre site) ne doit pas la déclencher."""
        token = tokens_de_connexion.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/auth/logout", headers=headers)

        assert response.status_code == 405

    def test_route_protegee_accessible_avec_un_jeton_valide(self, client, tokens_de_connexion):
        """Test d'accès avec un jeton valide issu de la fixture de session."""
        token = tokens_de_connexion.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/auth/protected-route", headers=headers)
        assert response.status_code == 200

    @pytest.mark.performance
    def test_connexions_repetees_limitees_par_un_code_429(self, client, activer_limitation_debit_pour_test):
        """Vérifie que la limitation de débit déclenche un code 429.

        Nécessite la fixture activer_limitation_debit_pour_test pour surcharger le réglage
        global DISABLE_RATE_LIMIT=1 et activer la limitation de débit pour ce test précis.
        """
        if os.getenv("CI") == "true" and os.getenv("SKIP_SLOW_TESTS") == "true":
            pytest.skip("Test de limitation de débit ignoré en CI")

        statuts = []
        for _ in range(302):
            # Adresse inconnue : sinon le compte de test serait bloqué par le délai après échecs
            response = client.post(
                "/auth/token",
                data={"username": "inconnu.limitation@test.com", "password": "wrong"}  # pragma: allowlist secret
            )
            statuts.append(response.status_code)

        # 300 essais par minute et par adresse sont acceptés, le 301e est refusé
        assert 429 not in statuts[:300]
        assert statuts[300] == 429

    def test_connexion_insensible_a_la_casse_de_l_email(self, client, identifiants_superadmin):
        """Test que la connexion par email est insensible à la casse."""
        upper_email = identifiants_superadmin["email"].upper()
        response = client.post(
            "/auth/token",
            data={
                "username": upper_email,
                "password": identifiants_superadmin["password"]
            }
        )
        assert response.status_code == 200
