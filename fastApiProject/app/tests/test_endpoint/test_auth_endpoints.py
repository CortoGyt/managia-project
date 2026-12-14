"""Tests des endpoints d'authentification : connexion, déconnexion, route protégée, limitation de débit."""

import pytest
from app.core.security import hacher_mot_de_passe


@pytest.mark.auth
class TestConnexionEtDeconnexion:
    """Tests des endpoints /auth (connexion, déconnexion, route protégée)."""

    def test_connexion_reussie_meme_avec_l_email_en_majuscules(self, client, identifiants_superadmin):
        """La connexion renvoie un jeton « bearer », et l'e-mail est comparé sans tenir compte de la casse."""
        response = client.post(
            "/auth/token",
            data={
                "username": identifiants_superadmin["email"].upper(),
                "password": identifiants_superadmin["password"]
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"].lower() == "bearer"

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
        """Un compte dont l'activation n'est pas terminée ne peut pas se connecter, même avec le bon mot de passe."""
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
        assert response.status_code == 401
        assert "configuration de votre compte n'est pas terminée" in response.json()["detail"]

    def test_deconnexion_efface_le_cookie(self, client, tokens_de_connexion):
        """La déconnexion répond 200 et renvoie un cookie access_token vidé et expiré."""
        token = tokens_de_connexion.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/auth/logout", headers=headers)

        assert response.status_code == 200
        assert "réussie" in response.json()["message"].lower()
        cookie = response.headers.get("set-cookie", "")
        assert cookie.startswith("access_token=")
        assert "max-age=0" in cookie.lower()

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

    def test_route_protegee_refusee_sans_jeton(self, client):
        """Sans jeton (ni cookie ni en-tête), une route protégée répond 401.

        Toutes les routes authentifiées passent par la même dépendance (obtenir_utilisateur_courant) :
        ce test est le seul test de ce refus, il n'est pas répété route par route.
        """
        response = client.get("/auth/protected-route")
        assert response.status_code == 401

    @pytest.mark.performance
    def test_connexions_repetees_limitees_par_un_code_429(self, client, activer_limitation_debit_pour_test):
        """Vérifie que la limitation de débit déclenche un code 429.

        Nécessite la fixture activer_limitation_debit_pour_test pour surcharger le réglage
        global DISABLE_RATE_LIMIT=1 et activer la limitation de débit pour ce test précis.
        """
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
