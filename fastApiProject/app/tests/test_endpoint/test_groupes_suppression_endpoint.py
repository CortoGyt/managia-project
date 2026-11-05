"""DELETE /groups/{id} : refusé tant qu'une session utilise le groupe (nécessite la base de test)."""


def test_suppression_refusee_si_une_session_utilise_le_groupe(
    authenticated_client, db_group_factory, db_session_factory, org_id_str
):
    groupe = db_group_factory(organism_id=org_id_str, membres=[])
    groupe_id = str(groupe["_id"])
    db_session_factory(organization_id=org_id_str, group_id=groupe_id)

    reponse = authenticated_client.delete(f"/groups/{groupe_id}")

    assert reponse.status_code == 409, reponse.text
    assert authenticated_client.get(f"/groups/{groupe_id}").status_code == 200


def test_suppression_acceptee_sans_session(
    authenticated_client, db_group_factory, org_id_str
):
    groupe = db_group_factory(organism_id=org_id_str, membres=[])
    groupe_id = str(groupe["_id"])

    reponse = authenticated_client.delete(f"/groups/{groupe_id}")

    assert reponse.status_code == 200, reponse.text
    assert authenticated_client.get(f"/groups/{groupe_id}").status_code == 404
