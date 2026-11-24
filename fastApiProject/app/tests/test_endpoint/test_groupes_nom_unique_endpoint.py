"""Nom de groupe unique par organisme (casse ignorée) : création et renommage (nécessite la base de test)."""


def _creer(client, nom, org_id_str, suivi_documents):
    reponse = client.post("/groups/create", json={"name": nom, "organism_id": org_id_str})
    if reponse.status_code == 201:
        suivi_documents.suivre_document("groupe", reponse.json()["_id"])
    return reponse


def test_creation_nom_deja_pris_refusee_casse_ignoree(client_authentifie, org_id_str, suivi_documents):
    assert _creer(client_authentifie, "Promo Unique", org_id_str, suivi_documents).status_code == 201
    assert _creer(client_authentifie, "promo unique", org_id_str, suivi_documents).status_code == 409
    assert _creer(client_authentifie, "  Promo Unique  ", org_id_str, suivi_documents).status_code == 409


def test_renommage_vers_nom_pris_refuse(client_authentifie, org_id_str, suivi_documents):
    _creer(client_authentifie, "Groupe Source", org_id_str, suivi_documents)
    autre = _creer(client_authentifie, "Groupe Cible", org_id_str, suivi_documents).json()["_id"]

    reponse = client_authentifie.put(f"/groups/{autre}", json={"name": "groupe source"})
    assert reponse.status_code == 409, reponse.text


def test_renommage_en_changeant_la_casse_de_son_propre_nom_accepte(client_authentifie, org_id_str, suivi_documents):
    groupe = _creer(client_authentifie, "Mon Groupe", org_id_str, suivi_documents).json()["_id"]

    reponse = client_authentifie.put(f"/groups/{groupe}", json={"name": "MON GROUPE"})
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["name"] == "MON GROUPE"
