"""
Modification de son propre compte depuis /users (nécessite la base de test) : un utilisateur ne peut
ni se désactiver ni changer son propre rôle, mais peut enregistrer sa ligne sans rien changer.
"""

from datetime import timedelta

from app.auth.oauth2 import creer_token_acces


def _entetes(email: str) -> dict:
    jeton = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {jeton}"}


class TestModificationDeSonPropreCompte:
    def test_se_desactiver_soi_meme_est_refuse(self, client, fabrique_utilisateur_en_base, db_organisme_factory, mongo_access):
        organisme = db_organisme_factory(org_code="MOISEUL1")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=organisme["_id"])

        reponse = client.put(
            f"/users/management/update/{admin['email']}",
            json={"is_active": False},
            headers=_entetes(admin["email"]),
        )

        assert reponse.status_code == 400, reponse.text
        assert mongo_access.utilisateurs_collection.find_one({"_id": admin["_id"]})["is_active"] is True

    def test_changer_son_propre_role_est_refuse(self, client, fabrique_utilisateur_en_base, db_organisme_factory, mongo_access):
        organisme = db_organisme_factory(org_code="MOISEUL2")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=organisme["_id"])

        reponse = client.put(
            f"/users/management/update/{admin['email']}",
            json={"roles": ["Formateur"]},
            headers=_entetes(admin["email"]),
        )

        assert reponse.status_code == 400, reponse.text
        assert mongo_access.utilisateurs_collection.find_one({"_id": admin["_id"]})["roles"] == ["Admin"]

    def test_enregistrer_sa_ligne_sans_changement_est_accepte(self, client, fabrique_utilisateur_en_base, db_organisme_factory):
        organisme = db_organisme_factory(org_code="MOISEUL3")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=organisme["_id"])

        reponse = client.put(
            f"/users/management/update/{admin['email']}",
            json={"roles": ["Admin"], "is_active": True},
            headers=_entetes(admin["email"]),
        )

        assert reponse.status_code == 200, reponse.text
