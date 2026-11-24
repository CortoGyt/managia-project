"""Nom de groupe unique par organisme (casse ignorée) : création et renommage (nécessite la base de test)."""


def _creer(client, nom, org_id_str, doc_tracker):
    reponse = client.post("/groups/create", json={"name": nom, "organism_id": org_id_str})
    if reponse.status_code == 201:
        doc_tracker.suivre_document("groupe", reponse.json()["_id"])
    return reponse


def test_creation_nom_deja_pris_refusee_casse_ignoree(authenticated_client, org_id_str, doc_tracker):
    assert _creer(authenticated_client, "Promo Unique", org_id_str, doc_tracker).status_code == 201
    assert _creer(authenticated_client, "promo unique", org_id_str, doc_tracker).status_code == 409
    assert _creer(authenticated_client, "  Promo Unique  ", org_id_str, doc_tracker).status_code == 409


def test_renommage_vers_nom_pris_refuse(authenticated_client, org_id_str, doc_tracker):
    _creer(authenticated_client, "Groupe Source", org_id_str, doc_tracker)
    autre = _creer(authenticated_client, "Groupe Cible", org_id_str, doc_tracker).json()["_id"]

    reponse = authenticated_client.put(f"/groups/{autre}", json={"name": "groupe source"})
    assert reponse.status_code == 409, reponse.text


def test_renommage_en_changeant_la_casse_de_son_propre_nom_accepte(authenticated_client, org_id_str, doc_tracker):
    groupe = _creer(authenticated_client, "Mon Groupe", org_id_str, doc_tracker).json()["_id"]

    reponse = authenticated_client.put(f"/groups/{groupe}", json={"name": "MON GROUPE"})
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["name"] == "MON GROUPE"
