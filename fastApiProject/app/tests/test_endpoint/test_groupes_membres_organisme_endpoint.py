"""Ajout de membres à un groupe : cloisonnement par organisme (nécessite la base de test)."""

from bson import ObjectId


def _preparer(db_user_factory, db_group_factory, org_id_str):
    groupe = db_group_factory(organism_id=org_id_str, membres=[])
    collegue = db_user_factory(organism_id=org_id_str)
    etranger = db_user_factory(organism_id=str(ObjectId()))
    return str(groupe["_id"]), str(collegue["_id"]), str(etranger["_id"])


def test_ajout_de_membre_du_meme_organisme(
    authenticated_client, db_user_factory, db_group_factory, org_id_str
):
    groupe_id, collegue_id, _ = _preparer(db_user_factory, db_group_factory, org_id_str)
    reponse = authenticated_client.post(f"/groups/{groupe_id}/members/{collegue_id}")
    assert reponse.status_code == 200, reponse.text
    assert collegue_id in reponse.json()["membres"]


def test_ajout_de_membre_d_un_autre_organisme_refuse(
    authenticated_client, db_user_factory, db_group_factory, org_id_str
):
    groupe_id, _, etranger_id = _preparer(db_user_factory, db_group_factory, org_id_str)
    reponse = authenticated_client.post(f"/groups/{groupe_id}/members/{etranger_id}")
    assert reponse.status_code == 404, reponse.text
    groupe = authenticated_client.get(f"/groups/{groupe_id}").json()
    assert etranger_id not in groupe["membres"]


def test_put_membres_d_un_autre_organisme_refuse(
    authenticated_client, db_user_factory, db_group_factory, org_id_str
):
    groupe_id, collegue_id, etranger_id = _preparer(
        db_user_factory, db_group_factory, org_id_str
    )
    reponse = authenticated_client.put(
        f"/groups/{groupe_id}", json={"membres": [collegue_id, etranger_id]}
    )
    assert reponse.status_code == 404, reponse.text
    groupe = authenticated_client.get(f"/groups/{groupe_id}").json()
    assert groupe["membres"] == []


def test_put_membres_valides_dedoublonnes(
    authenticated_client, db_user_factory, db_group_factory, org_id_str
):
    groupe_id, collegue_id, _ = _preparer(db_user_factory, db_group_factory, org_id_str)
    reponse = authenticated_client.put(
        f"/groups/{groupe_id}", json={"membres": [collegue_id, collegue_id]}
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["membres"] == [collegue_id]


def test_put_membres_identifiant_invalide(
    authenticated_client, db_user_factory, db_group_factory, org_id_str
):
    groupe_id, _, _ = _preparer(db_user_factory, db_group_factory, org_id_str)
    reponse = authenticated_client.put(
        f"/groups/{groupe_id}", json={"membres": ["pas-un-objectid"]}
    )
    assert reponse.status_code == 400, reponse.text


def test_put_nom_seul_inchange(
    authenticated_client, db_user_factory, db_group_factory, org_id_str
):
    groupe_id, _, _ = _preparer(db_user_factory, db_group_factory, org_id_str)
    reponse = authenticated_client.put(
        f"/groups/{groupe_id}", json={"name": "Nouveau nom"}
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["name"] == "Nouveau nom"
