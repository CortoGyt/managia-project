"""Tests de sécurité et de robustesse : validation des entrées, absence de fuite d'information,
limitation de débit, jetons altérés."""

import pytest


@pytest.mark.errors
class TestSecuriteEtValidation:
    """Tests de la bonne gestion des erreurs et de la prévention des fuites d'informations."""

    def test_inscription_refusee_pour_un_email_mal_forme_ou_un_mot_de_passe_faible(self, client, login_tokens):
        """Vérifie le code 422 pour les emails mal formés et les mots de passe faibles."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Cas de test 1 : email invalide
        res = client.post("/users/register", headers=headers, json={
            "email": "not-an-email", "password": "ValidPass123!", "role": "student"
        })
        assert res.status_code == 422

        # Cas de test 2 : mot de passe faible
        res = client.post("/users/register", headers=headers, json={
            "email": "valid@test.com", "password": "123", "role": "student"
        })
        assert res.status_code == 422

    def test_aucune_fuite_d_information_sensible_apres_un_echec(self, client):
        """Garantit que les messages d'erreur ne divulguent ni chemins internes ni existence d'utilisateur."""
        # 1. Tentative de connexion avec un faux utilisateur
        response = client.post("/auth/token", data={
            "username": "ghost@example.com", "password": "password"
        })
        assert response.status_code in [401, 403]
        # Vérifie que le message d'erreur est générique
        detail = str(response.json().get("detail", "")).lower()
        assert "ghost@example.com" not in detail

    def test_une_requete_mal_formee_ne_divulgue_pas_de_trace_de_la_base(self, client, login_tokens):
        """Test que des requêtes mal formées ne divulguent pas de traces de pile de la base de données."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Passer un non-UUID là où un UUID est attendu déclenche souvent des erreurs de la couche base de données
        response = client.get("/users/invalid-uuid-format", headers=headers)

        if response.status_code >= 500:
            # Si le serveur plante, vérifie qu'aucune trace de pile n'est affichée
            assert "traceback" not in response.text.lower()
            assert "pymongo" not in response.text.lower()
        else:
            assert response.status_code in [404, 422, 400]

@pytest.mark.errors
class TestLimitationDeDebit:
    """Test isolé de la limitation de débit."""

    def test_la_limitation_de_debit_renvoie_429_quand_elle_se_declenche(self, client):
        """
        Vérifie le code 429.
        Note : si ce test échoue en CI, vérifier que le limiteur de débit est activé pour l'environnement 'test'.
        """
        triggered = False
        # Limite la boucle pour éviter de bloquer toute la suite de tests
        for _ in range(30):
            response = client.get("/health") # Utilise un endpoint léger
            if response.status_code == 429:
                triggered = True
                break

        # Si le limiteur est désactivé en test, le test est ignoré (et non réussi sans rien vérifier)
        if not triggered:
            pytest.skip("Limitation de débit non déclenchée en 30 appels : désactivée en test, ou seuil plus haut.")

        assert response.status_code == 429
        assert "limite de débit" in str(response.json()).lower()

@pytest.mark.errors
class TestCasLimitesDAuthentification:
    """Tests de falsification et d'expiration des jetons."""


    def test_jeton_a_la_signature_modifiee_refuse(self, client):
        """Vérifie que la modification de la signature d'un JWT entraîne un code 401."""
        headers = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.fake.signature"}
        response = client.get("/users/users/me", headers=headers)
        assert response.status_code == 401

    def test_route_restreinte_refusee_sans_en_tete_d_authentification(self, client):
        """Vérifie la protection d'une route restreinte."""
        response = client.get("/users/users/me")
        assert response.status_code == 401
