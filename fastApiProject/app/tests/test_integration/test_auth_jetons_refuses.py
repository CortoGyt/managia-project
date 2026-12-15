"""
Test d'intégration : refus des jetons qui ne doivent pas ouvrir une session
(jeton sans identité, jeton d'activation ou de réinitialisation, compte illisible en base).
Dans chaque cas, la réponse attendue est 401 (le front renvoie alors vers /sign-in).
"""
from datetime import timedelta

from app.auth.oauth2 import creer_token_acces, creer_token_session

MOT_DE_PASSE = "MotDePasseTest123!"  # pragma: allowlist secret


def _entete(jeton: str) -> dict:
    return {"Authorization": f"Bearer {jeton}"}


class TestJetonsRefuses:
    def test_jeton_sans_identite_refuse(self, client):
        """Un jeton bien signé mais sans « sub » ne désigne personne : 401."""
        jeton = creer_token_acces(data={"role": "SuperAdmin"}, expires_delta=timedelta(minutes=5))

        reponse = client.get("/auth/protected-route", headers=_entete(jeton))

        assert reponse.status_code == 401, reponse.text

    def test_jeton_activation_refuse_comme_jeton_de_connexion(self, client, fabrique_utilisateur_en_base):
        """
        Les liens d'activation et de réinitialisation portent un jeton signé avec la même clé.
        Présenté comme jeton de connexion, il doit être refusé, sinon un lien reçu par e-mail
        donnerait accès au compte sans mot de passe.
        """
        utilisateur = fabrique_utilisateur_en_base(password=MOT_DE_PASSE)
        for nom_de_session in ("password_reset", "activation"):
            jeton = creer_token_session(
                email=utilisateur["email"], session_name=nom_de_session, expires_delta=timedelta(minutes=5)
            )

            reponse = client.get("/auth/protected-route", headers=_entete(jeton))

            assert reponse.status_code == 401, f"{nom_de_session} : {reponse.text}"

    def test_compte_illisible_en_base_refuse(self, client, fabrique_utilisateur_en_base, mongo_access):
        """Un compte dont les données ne passent plus la validation (rôle inconnu) est refusé en 401, pas en 500."""
        utilisateur = fabrique_utilisateur_en_base(password=MOT_DE_PASSE)
        connexion = client.post("/auth/token", data={"username": utilisateur["email"], "password": MOT_DE_PASSE})
        assert connexion.status_code == 200, connexion.text

        mongo_access.utilisateurs_collection.update_one({"_id": utilisateur["_id"]}, {"$set": {"roles": ["RoleInconnu"]}})

        reponse = client.get("/auth/protected-route")
        assert reponse.status_code == 401, reponse.text
