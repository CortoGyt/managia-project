"""
Tests d'intégration pour /auth/finalize-signup couvrant les DEUX usages du lien
'/sign-up?session_token=...' :
- première activation d'un compte encore PENDING (créé par invitation/import CSV)
- réinitialisation du mot de passe d'un compte déjà configuré

Avant le fix, le second cas renvoyait toujours une 400 "Ce compte a déjà été
configuré" et ne modifiait jamais le mot de passe en base : aucune
réinitialisation de mot de passe ne fonctionnait pour un compte actif.
"""

from datetime import timedelta

from app.auth.oauth2 import create_session_token
from app.core.security import verify_password


class TestFinalizeSignupActivationAndReset:
    def test_finalize_signup_activates_pending_account(self, client, db_user_factory):
        """Un compte encore PENDING doit être activé (is_configured/is_active=True) par finalize-signup."""
        user = db_user_factory(
            hashed_password="PENDING",  # pragma: allowlist secret
            is_active=False,
            is_configured=False,
        )
        token = create_session_token(
            email=user["email"],
            session_name="invite",
            expires_delta=timedelta(days=1),
        )

        response = client.post(
            "/auth/finalize-signup",
            json={"token": token, "password": "NewStrongPass123"},  # pragma: allowlist secret
        )

        assert response.status_code == 200, response.text
        assert response.json()["message"] == "Compte configuré avec succès."

    def test_finalize_signup_resets_password_on_already_active_account(self, client, db_user_factory):
        """
        Régression : un compte déjà configuré doit pouvoir changer son mot de passe
        via le même lien (ex: envoyé par 'Envoyer une réinitialisation de mot de passe'),
        sans se faire bloquer par l'erreur 'Ce compte a déjà été configuré'.
        """
        user = db_user_factory(password="OldPassword123")  # pragma: allowlist secret
        assert user["is_active"] is True
        assert user["is_configured"] is True

        token = create_session_token(
            email=user["email"],
            session_name="password_reset",
            expires_delta=timedelta(days=1),
        )

        response = client.post(
            "/auth/finalize-signup",
            json={"token": token, "password": "BrandNewPass456"},  # pragma: allowlist secret
        )

        assert response.status_code == 200, response.text
        assert response.json()["message"] == "Mot de passe mis à jour avec succès."

        # Le login avec l'ANCIEN mot de passe doit désormais échouer...
        old_login = client.post(
            "/auth/token",
            data={"username": user["email"], "password": "OldPassword123"},  # pragma: allowlist secret
        )
        assert old_login.status_code == 401

        # ...et le login avec le NOUVEAU mot de passe doit réussir.
        new_login = client.post(
            "/auth/token",
            data={"username": user["email"], "password": "BrandNewPass456"},  # pragma: allowlist secret
        )
        assert new_login.status_code == 200, new_login.text

    def test_finalize_signup_reset_does_not_reactivate_disabled_account(self, client, db_user_factory, mongo_access):
        """
        Un compte désactivé par un admin (is_active=False) qui réinitialise son mot de
        passe via ce même lien ne doit PAS redevenir actif automatiquement : seul le
        hash du mot de passe doit changer.
        """
        user = db_user_factory(password="OldPassword123", is_active=False)  # pragma: allowlist secret

        token = create_session_token(
            email=user["email"],
            session_name="password_reset",
            expires_delta=timedelta(days=1),
        )

        response = client.post(
            "/auth/finalize-signup",
            json={"token": token, "password": "BrandNewPass456"},  # pragma: allowlist secret
        )

        assert response.status_code == 200, response.text

        refreshed = mongo_access.users_collection.find_one({"email": user["email"]})
        assert refreshed["is_active"] is False
        assert verify_password("BrandNewPass456", refreshed["hashed_password"])  # pragma: allowlist secret
