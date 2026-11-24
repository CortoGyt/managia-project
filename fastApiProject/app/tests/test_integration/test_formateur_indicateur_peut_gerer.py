"""
Test d'intégration : `can_manage` sur /users/management/accessible.

AVANT CE FIX : un Formateur animant une session liée à un groupe dont il n'est pas
membre direct voyait les élèves de ce groupe dans /users/management/accessible
(règle large de filtre_groupes_du_formateur : membre OU session), mais toute action
d'écriture sur ces élèves (modifier, désactiver, supprimer, réinitialiser le mot de
passe) échouait en 403 via _verifier_permission_gestion/_partage_un_groupe_avec (règle
stricte : membre direct des deux côtés). Le front n'avait aucun moyen de distinguer
les deux cas et affichait des boutons qui échouaient systématiquement.

Ce test vérifie que le champ `can_manage` de la réponse enrichie reflète bien, par
utilisateur, s'il est réellement gérable (pas seulement visible) par le Formateur
courant, pour que le front puisse masquer les actions refusées.
"""

from datetime import timedelta

from app.auth.oauth2 import create_access_token


def _formateur_headers(email: str) -> dict:
    token = create_access_token(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {token}"}


class TestIndicateurPeutGererDuFormateur:
    def test_can_manage_false_pour_un_eleve_vu_seulement_via_session(
        self, client, db_user_factory, db_organisme_factory, db_group_factory, db_session_factory
    ):
        org = db_organisme_factory(org_code="FMTCANMANAGE1")
        formateur = db_user_factory(roles=["Formateur"], organism_id=org["_id"])
        formé = db_user_factory(roles=["Formé"], organism_id=org["_id"])

        # Le formateur n'est PAS membre du groupe : il ne le voit que via sa session.
        groupe = db_group_factory(organism_id=org["_id"], membres=[str(formé["_id"])])
        db_session_factory(
            organization_id=str(org["_id"]),
            formateur_id=str(formateur["_id"]),
            group_id=str(groupe["_id"]),
        )

        headers = _formateur_headers(formateur["email"])
        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200, response.text

        entries = {u["email"]: u for u in response.json()}
        assert formé["email"] in entries, "l'élève doit rester visible (règle large)"
        assert entries[formé["email"]]["can_manage"] is False, (
            "can_manage doit être faux : le formateur n'est pas membre direct du groupe"
        )

        # Cohérence avec la règle réelle d'écriture : l'action est bien refusée.
        update_resp = client.put(
            f"/users/management/update/{formé['email']}",
            json={"roles": ["Formé"]},
            headers=headers,
        )
        assert update_resp.status_code == 403, update_resp.text

    def test_can_manage_true_pour_un_eleve_du_meme_groupe(
        self, client, db_user_factory, db_organisme_factory, db_group_factory
    ):
        org = db_organisme_factory(org_code="FMTCANMANAGE2")
        formateur = db_user_factory(roles=["Formateur"], organism_id=org["_id"])
        formé = db_user_factory(roles=["Formé"], organism_id=org["_id"])
        db_group_factory(
            organism_id=org["_id"],
            membres=[str(formateur["_id"]), str(formé["_id"])],
        )

        headers = _formateur_headers(formateur["email"])
        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200, response.text

        entries = {u["email"]: u for u in response.json()}
        assert entries[formé["email"]]["can_manage"] is True
