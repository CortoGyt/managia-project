"""
Tests d'intégration : portée (scoping) du rôle Formateur sur /users/management/*.

AVANT CE FIX : _check_management_permission (et managed_get_user) comparaient un
champ `group_id` qui n'existe plus sur le document utilisateur depuis la refonte
multi-groupes (l'appartenance passe désormais par group_db.membres[]). Les deux
côtés de la comparaison valaient donc toujours None, et le contrôle de portée du
Formateur ne bloquait plus jamais rien : un Formateur pouvait consulter, modifier,
désactiver ou supprimer n'importe quel Formé/Formateur de n'importe quel organisme,
et même en créer un dans un organisme qui n'est pas le sien en fournissant
simplement un organism_id valide dans la requête.

Ces tests vérifient que :
1. Un Formateur garde l'accès à un utilisateur de son propre groupe/organisme.
2. Un Formateur est bloqué sur un utilisateur du même organisme mais d'un AUTRE groupe.
3. Un Formateur est bloqué s'il tente de créer un utilisateur dans un AUTRE organisme.
4. Un Formateur peut toujours créer un utilisateur dans son PROPRE organisme.
"""

from datetime import timedelta

from app.auth.oauth2 import create_session_token


def _formateur_headers(email: str) -> dict:
    token = create_session_token(
        email=email,
        session_name="test_formateur_scoping",
        expires_delta=timedelta(days=1),
    )
    return {"Authorization": f"Bearer {token}"}


class TestFormateurManagementScoping:
    def test_formateur_can_access_user_in_own_group(
        self, client, db_user_factory, db_organisme_factory, db_group_factory
    ):
        org = db_organisme_factory(org_code="FMTSCOPE1")
        formateur = db_user_factory(roles=["Formateur"], organism_id=org["_id"])
        formé = db_user_factory(roles=["Formé"], organism_id=org["_id"])
        db_group_factory(
            organism_id=org["_id"],
            membres=[str(formateur["_id"]), str(formé["_id"])],
        )
        headers = _formateur_headers(formateur["email"])

        get_resp = client.get(f"/users/management/user/{formé['email']}", headers=headers)
        assert get_resp.status_code == 200, get_resp.text

        update_resp = client.put(
            f"/users/management/update/{formé['email']}",
            json={"roles": ["Formé"]},
            headers=headers,
        )
        assert update_resp.status_code in (200, 204), update_resp.text

    def test_formateur_cannot_access_user_in_different_group_same_org(
        self, client, db_user_factory, db_organisme_factory, db_group_factory
    ):
        org = db_organisme_factory(org_code="FMTSCOPE2")
        formateur = db_user_factory(roles=["Formateur"], organism_id=org["_id"])
        other_group_formé = db_user_factory(roles=["Formé"], organism_id=org["_id"])

        # Le formateur a bien un groupe, mais la cible n'y est PAS (groupe différent).
        db_group_factory(organism_id=org["_id"], membres=[str(formateur["_id"])])
        db_group_factory(organism_id=org["_id"], membres=[str(other_group_formé["_id"])])

        headers = _formateur_headers(formateur["email"])

        get_resp = client.get(f"/users/management/user/{other_group_formé['email']}", headers=headers)
        assert get_resp.status_code == 403, get_resp.text

        update_resp = client.put(
            f"/users/management/update/{other_group_formé['email']}",
            json={"roles": ["Formé"]},
            headers=headers,
        )
        assert update_resp.status_code == 403, update_resp.text

        deactivate_resp = client.post(
            f"/users/management/set_inactive/{other_group_formé['email']}", headers=headers
        )
        assert deactivate_resp.status_code == 403, deactivate_resp.text

        delete_resp = client.delete(f"/users/management/delete/{other_group_formé['email']}", headers=headers)
        assert delete_resp.status_code == 403, delete_resp.text

    def test_formateur_cannot_create_user_in_different_organism(
        self, client, db_user_factory, db_organisme_factory, doc_tracker
    ):
        own_org = db_organisme_factory(org_code="FMTSCOPE3A")
        other_org = db_organisme_factory(org_code="FMTSCOPE3B")
        formateur = db_user_factory(roles=["Formateur"], organism_id=own_org["_id"])
        headers = _formateur_headers(formateur["email"])

        response = client.post(
            "/users/management/create",
            json={
                "email": f"cross_org_{other_org['_id']}@test.com",
                "nom": "Test",
                "prenom": "CrossOrg",
                "roles": ["Formé"],
                "organism_id": str(other_org["_id"]),
            },
            headers=headers,
        )

        assert response.status_code == 403, response.text
        if response.status_code == 201:
            # Filet de sécurité : si jamais la création passait, la nettoyer quand même.
            created_id = response.json().get("id") or response.json().get("_id")
            if created_id:
                doc_tracker.track("users", created_id)

    def test_formateur_can_still_create_user_in_own_organism(
        self, client, db_user_factory, db_organisme_factory, doc_tracker
    ):
        org = db_organisme_factory(org_code="FMTSCOPE4")
        formateur = db_user_factory(roles=["Formateur"], organism_id=org["_id"])
        headers = _formateur_headers(formateur["email"])
        new_email = f"same_org_{org['_id']}@test.com"

        response = client.post(
            "/users/management/create",
            json={
                "email": new_email,
                "nom": "Test",
                "prenom": "SameOrg",
                "roles": ["Formé"],
                "organism_id": str(org["_id"]),
            },
            headers=headers,
        )

        assert response.status_code in (200, 201), response.text
        created_id = response.json().get("id") or response.json().get("_id")
        if created_id:
            doc_tracker.track("users", created_id)
