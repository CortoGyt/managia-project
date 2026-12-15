"""
Test de GET /users/management/accessible : chaque utilisateur est enrichi du nom de son organisme
et des noms de ses groupes.
"""

from app.tests.conftest import ID_ORG_TEST


def test_la_liste_donne_le_nom_de_l_organisme_et_des_groupes(
    client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base
):
    forme = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=ID_ORG_TEST)
    fabrique_groupe_en_base(name="Groupe enrichi", organism_id=str(ID_ORG_TEST), membres=[str(forme["_id"])])

    response = client_authentifie.get("/users/management/accessible")

    assert response.status_code == 200, response.text
    entree = None
    for utilisateur in response.json():
        if utilisateur["email"] == forme["email"]:
            entree = utilisateur
    assert entree is not None, response.json()
    assert entree["organism_name"] == "Test Organization"
    assert entree["group_names"] == ["Groupe enrichi"]
