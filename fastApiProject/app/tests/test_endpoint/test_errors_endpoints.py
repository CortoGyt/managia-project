"""Tests de sécurité et de robustesse : validation des entrées, absence de fuite d'information,
jeton à la signature modifiée."""

import pytest


@pytest.mark.errors
class TestSecuriteEtValidation:
    """Tests de la bonne gestion des erreurs et de la prévention des fuites d'informations."""

    def test_inscription_refusee_pour_un_email_mal_forme_ou_un_mot_de_passe_faible(self, client, tokens_de_connexion):
        """Un email mal formé, puis un mot de passe faible, donnent 422 sur le champ en cause."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # Cas de test 1 : email invalide
        res = client.post("/users/register", headers=headers, json={
            "email": "not-an-email", "password": "ValidPass123!", "nom": "Test", "prenom": "User"
        })
        assert res.status_code == 422
        champs = []
        for erreur in res.json()["errors"]:
            champs.append(erreur["field"])
        assert champs == ["body → email"]

        # Cas de test 2 : mot de passe faible
        res = client.post("/users/register", headers=headers, json={
            "email": "valid@test.com", "password": "123", "nom": "Test", "prenom": "User"
        })
        assert res.status_code == 422
        champs = []
        for erreur in res.json()["errors"]:
            champs.append(erreur["field"])
        assert champs == ["body → password"]

    def test_aucune_fuite_d_information_sensible_apres_un_echec(self, client):
        """Un compte inconnu reçoit le même message générique qu'un mauvais mot de passe :
        on ne peut pas savoir si le compte existe."""
        response = client.post("/auth/token", data={
            "username": "ghost@example.com", "password": "password"
        })
        assert response.status_code == 401
        assert response.json()["detail"] == "Email ou mot de passe invalide"


@pytest.mark.errors
class TestCasLimitesDAuthentification:
    """Tests de falsification des jetons."""

    def test_jeton_a_la_signature_modifiee_refuse(self, client, tokens_de_connexion):
        """Un vrai jeton de connexion dont la signature est modifiée est refusé (401)."""
        jeton = tokens_de_connexion["superadmin"]

        # Témoin : le jeton intact est accepté
        response = client.get("/users/users/me", headers={"Authorization": f"Bearer {jeton}"})
        assert response.status_code == 200

        # Le premier caractère de la signature est remplacé par un autre
        entete, contenu, signature = jeton.split(".")
        if signature[0] == "A":
            nouveau_caractere = "B"
        else:
            nouveau_caractere = "A"
        jeton_modifie = f"{entete}.{contenu}.{nouveau_caractere}{signature[1:]}"

        response = client.get("/users/users/me", headers={"Authorization": f"Bearer {jeton_modifie}"})
        assert response.status_code == 401
