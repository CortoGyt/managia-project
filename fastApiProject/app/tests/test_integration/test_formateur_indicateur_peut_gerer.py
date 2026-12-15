"""
Test d'intégration : `can_manage` sur /users/management/accessible.

Un Formateur voit aussi les élèves des groupes dont il anime une session, mais ne peut
les gérer que s'il est membre direct du groupe : `can_manage` le dit, par utilisateur,
pour que le front masque les actions qui seraient refusées.
"""

from datetime import timedelta

from app.auth.oauth2 import creer_token_acces


def _formateur_headers(email: str) -> dict:
    token = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {token}"}


class TestIndicateurPeutGererDuFormateur:
    def test_can_manage_false_pour_un_eleve_vu_seulement_via_session(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, fabrique_groupe_en_base, fabrique_session_en_base
    ):
        org = db_organisme_factory(org_code="FMTCANMANAGE1")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])
        formé = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        # Le formateur n'est PAS membre du groupe : il ne le voit que via sa session.
        groupe = fabrique_groupe_en_base(organism_id=org["_id"], membres=[str(formé["_id"])])
        fabrique_session_en_base(
            organization_id=str(org["_id"]),
            formateur_id=str(formateur["_id"]),
            group_id=str(groupe["_id"]),
        )

        headers = _formateur_headers(formateur["email"])
        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200, response.text

        entries = {}
        for u in response.json():
            entries[u["email"]] = u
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
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, fabrique_groupe_en_base
    ):
        org = db_organisme_factory(org_code="FMTCANMANAGE2")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])
        formé = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])
        fabrique_groupe_en_base(
            organism_id=org["_id"],
            membres=[str(formateur["_id"]), str(formé["_id"])],
        )

        headers = _formateur_headers(formateur["email"])
        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200, response.text

        entries = {}
        for u in response.json():
            entries[u["email"]] = u
        assert entries[formé["email"]]["can_manage"] is True
