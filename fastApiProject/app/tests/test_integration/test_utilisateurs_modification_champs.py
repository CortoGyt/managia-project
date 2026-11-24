"""
Champs acceptés par la modification d'un utilisateur (nécessite la base de test).

`is_configured` n'est posé que par l'activation du compte via le lien reçu par e-mail : la route de
modification le refuse explicitement (422) au lieu de l'ignorer.
"""

from datetime import timedelta

from app.auth.oauth2 import create_access_token


def _entetes(email: str) -> dict:
    jeton = create_access_token(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {jeton}"}


class TestChampsDeModificationDUnUtilisateur:
    def test_is_configured_est_refuse(self, client, db_user_factory, db_organisme_factory, mongo_access):
        organisme = db_organisme_factory(org_code="MODCHP1")
        admin = db_user_factory(roles=["Admin"], organism_id=organisme["_id"])
        cible = db_user_factory(roles=["Formé"], organism_id=organisme["_id"], is_configured=False)

        reponse = client.put(
            f"/users/management/update/{cible['email']}",
            json={"is_configured": True},
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 422, reponse.text

        enregistre = mongo_access.utilisateurs_collection.find_one({"email": cible["email"]})
        assert enregistre["is_configured"] is False

    def test_is_active_reste_modifiable(self, client, db_user_factory, db_organisme_factory, mongo_access):
        organisme = db_organisme_factory(org_code="MODCHP2")
        admin = db_user_factory(roles=["Admin"], organism_id=organisme["_id"])
        cible = db_user_factory(roles=["Formé"], organism_id=organisme["_id"])

        reponse = client.put(
            f"/users/management/update/{cible['email']}",
            json={"is_active": False},
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 200, reponse.text

        enregistre = mongo_access.utilisateurs_collection.find_one({"email": cible["email"]})
        assert enregistre["is_active"] is False
