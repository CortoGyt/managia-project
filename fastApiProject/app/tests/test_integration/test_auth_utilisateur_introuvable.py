"""
Test d'intégration de M1 (audit du 30/10/2026) : un jeton dont le compte n'existe plus
répond 401, pour que le front redirige vers /sign-in.

Avant le correctif, get_user_by_email levait ResourceNotFoundException : la réponse était un 404
« User not found », que le front traite comme une erreur ordinaire (aucune redirection).
Deux cas : compte supprimé, et e-mail modifié depuis la connexion (le jeton porte l'ancien e-mail).
"""

from uuid import uuid4


def _connecter(client, utilisateur):
    """Connexion par le vrai endpoint : le client garde le cookie access_token."""
    connexion = client.post(
        "/auth/token",
        data={"username": utilisateur["email"], "password": "MotDePasseTest123!"},  # pragma: allowlist secret
    )
    assert connexion.status_code == 200, connexion.text
    reponse = client.get("/auth/protected-route")
    assert reponse.status_code == 200, reponse.text


class TestUtilisateurIntrouvable:
    def test_jeton_d_un_compte_supprime_repond_401(self, client, db_user_factory, mongo_access):
        utilisateur = db_user_factory(password="MotDePasseTest123!")  # pragma: allowlist secret
        _connecter(client, utilisateur)

        mongo_access.users_collection.delete_one({"_id": utilisateur["_id"]})

        reponse = client.get("/auth/protected-route")
        assert reponse.status_code == 401, reponse.text

    def test_jeton_d_un_compte_dont_l_email_a_change_repond_401(self, client, db_user_factory, mongo_access):
        utilisateur = db_user_factory(password="MotDePasseTest123!")  # pragma: allowlist secret
        _connecter(client, utilisateur)

        nouvel_email = f"renomme.{uuid4().hex[:8]}@test.com"
        mongo_access.users_collection.update_one({"_id": utilisateur["_id"]}, {"$set": {"email": nouvel_email}})

        reponse = client.get("/auth/protected-route")
        assert reponse.status_code == 401, reponse.text
