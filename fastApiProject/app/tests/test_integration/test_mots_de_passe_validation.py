"""
Tests d'intégration des règles de mot de passe à la finalisation d'un compte (/auth/finalize-signup) :
un mot de passe non conforme est refusé en 422 avec le message du validateur, avant même la lecture du jeton.
"""

import pytest


class TestErreursDeValidationDuMotDePasse:

    @pytest.mark.parametrize(
        "mot_de_passe, message",
        [
            ("Abc1", "Le mot de passe doit contenir au moins 6 caractères"),
            ("test123", "Le mot de passe doit contenir au moins une lettre majuscule"),
            ("AbcDefg", "Le mot de passe doit contenir au moins un chiffre"),
        ],
    )
    def test_finalisation_refusee_pour_un_mot_de_passe_non_conforme(self, client, mot_de_passe, message):
        response = client.post(
            "/auth/finalize-signup",
            json={"token": "dummy_token", "password": mot_de_passe},  # pragma: allowlist secret
        )

        assert response.status_code == 422, response.text
        assert response.json()["detail"] == message

    def test_mot_de_passe_valide_puis_echec_sur_un_jeton_invalide(self, client):
        """Le mot de passe est conforme : c'est le jeton qui est refusé."""
        response = client.post(
            "/auth/finalize-signup",
            json={"token": "invalid_token_xyz", "password": "ValidPass123"},  # pragma: allowlist secret
        )

        assert response.status_code == 400, response.text
        assert response.json()["detail"] == "Le lien d'activation est invalide ou a expiré."
