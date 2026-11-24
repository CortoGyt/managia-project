"""DELETE /groups/{id} : refusé tant qu'une session utilise le groupe (nécessite la base de test)."""


def test_suppression_refusee_si_une_session_utilise_le_groupe(
    client_authentifie, fabrique_groupe_en_base, fabrique_session_en_base, org_id_str
):
    groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])
    groupe_id = str(groupe["_id"])
    fabrique_session_en_base(organization_id=org_id_str, group_id=groupe_id)

    reponse = client_authentifie.delete(f"/groups/{groupe_id}")

    assert reponse.status_code == 409, reponse.text
    assert client_authentifie.get(f"/groups/{groupe_id}").status_code == 200


def test_suppression_acceptee_sans_session(
    client_authentifie, fabrique_groupe_en_base, org_id_str
):
    groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])
    groupe_id = str(groupe["_id"])

    reponse = client_authentifie.delete(f"/groups/{groupe_id}")

    assert reponse.status_code == 200, reponse.text
    assert client_authentifie.get(f"/groups/{groupe_id}").status_code == 404
