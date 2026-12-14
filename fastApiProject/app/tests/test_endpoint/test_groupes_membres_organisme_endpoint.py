"""Membres d'un groupe : ajout et remplacement, cloisonnés par organisme (nécessite la base de test)."""

from bson import ObjectId


def _preparer(fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str):
    groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])
    collegue = fabrique_utilisateur_en_base(organism_id=org_id_str)
    etranger = fabrique_utilisateur_en_base(organism_id=str(ObjectId()))
    return str(groupe["_id"]), str(collegue["_id"]), str(etranger["_id"])


def test_ajout_de_membre_cloisonne_par_organisme(
    client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
):
    groupe_id, collegue_id, etranger_id = _preparer(
        fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
    )

    # Un collègue du même organisme est ajouté
    reponse = client_authentifie.post(f"/groups/{groupe_id}/members/{collegue_id}")
    assert reponse.status_code == 200, reponse.text
    assert collegue_id in reponse.json()["membres"]

    # Un utilisateur d'un autre organisme est refusé
    reponse = client_authentifie.post(f"/groups/{groupe_id}/members/{etranger_id}")
    assert reponse.status_code == 404, reponse.text
    groupe = client_authentifie.get(f"/groups/{groupe_id}").json()
    assert etranger_id not in groupe["membres"]


def test_put_membres_d_un_autre_organisme_refuse(
    client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
):
    groupe_id, collegue_id, etranger_id = _preparer(
        fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
    )
    reponse = client_authentifie.put(
        f"/groups/{groupe_id}", json={"membres": [collegue_id, etranger_id]}
    )
    assert reponse.status_code == 404, reponse.text
    groupe = client_authentifie.get(f"/groups/{groupe_id}").json()
    assert groupe["membres"] == []


def test_put_membres_valides_dedoublonnes(
    client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
):
    groupe_id, collegue_id, _ = _preparer(fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str)
    reponse = client_authentifie.put(
        f"/groups/{groupe_id}", json={"membres": [collegue_id, collegue_id]}
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["membres"] == [collegue_id]


def test_put_membres_identifiant_invalide(
    client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
):
    groupe_id, _, _ = _preparer(fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str)
    reponse = client_authentifie.put(
        f"/groups/{groupe_id}", json={"membres": ["pas-un-objectid"]}
    )
    assert reponse.status_code == 400, reponse.text


def test_put_du_nom_seul_garde_les_membres(
    client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str
):
    groupe_id, collegue_id, _ = _preparer(fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str)
    ajout = client_authentifie.post(f"/groups/{groupe_id}/members/{collegue_id}")
    assert ajout.status_code == 200, ajout.text

    reponse = client_authentifie.put(
        f"/groups/{groupe_id}", json={"name": "Nouveau nom"}
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["name"] == "Nouveau nom"
    assert reponse.json()["membres"] == [collegue_id]
