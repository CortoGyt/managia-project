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

from app.auth.oauth2 import creer_token_session
from app.core.security import verifier_mot_de_passe


class TestActivationEtReinitialisationParFinalisation:
    def test_la_finalisation_active_un_compte_en_attente(self, client, fabrique_utilisateur_en_base):
        """Un compte encore PENDING doit être activé (is_configured/is_active=True) par finalize-signup."""
        user = fabrique_utilisateur_en_base(
            hashed_password="PENDING",  # pragma: allowlist secret
            is_active=False,
            is_configured=False,
        )
        token = creer_token_session(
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

    def test_la_finalisation_reinitialise_le_mot_de_passe_d_un_compte_deja_actif(self, client, fabrique_utilisateur_en_base):
        """
        Régression : un compte déjà configuré doit pouvoir changer son mot de passe
        via le même lien (ex: envoyé par 'Envoyer une réinitialisation de mot de passe'),
        sans se faire bloquer par l'erreur 'Ce compte a déjà été configuré'.
        """
        user = fabrique_utilisateur_en_base(password="OldPassword123")  # pragma: allowlist secret
        assert user["is_active"] is True
        assert user["is_configured"] is True

        token = creer_token_session(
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

    def test_la_reinitialisation_ne_reactive_pas_un_compte_desactive(self, client, fabrique_utilisateur_en_base, mongo_access):
        """
        Un compte désactivé par un admin (is_active=False) qui réinitialise son mot de
        passe via ce même lien ne doit PAS redevenir actif automatiquement : seul le
        hash du mot de passe doit changer.
        """
        user = fabrique_utilisateur_en_base(password="OldPassword123", is_active=False)  # pragma: allowlist secret

        token = creer_token_session(
            email=user["email"],
            session_name="password_reset",
            expires_delta=timedelta(days=1),
        )

        response = client.post(
            "/auth/finalize-signup",
            json={"token": token, "password": "BrandNewPass456"},  # pragma: allowlist secret
        )

        assert response.status_code == 200, response.text

        refreshed = mongo_access.utilisateurs_collection.find_one({"email": user["email"]})
        assert refreshed["is_active"] is False
        assert verifier_mot_de_passe("BrandNewPass456", refreshed["hashed_password"])  # pragma: allowlist secret
