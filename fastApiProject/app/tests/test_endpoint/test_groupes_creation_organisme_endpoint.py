"""POST /groups/create : cloisonnement par organisme (nécessite la base de test)."""

from bson import ObjectId


def test_admin_ne_cree_pas_dans_un_autre_organisme(authenticated_client):
    reponse = authenticated_client.post(
        "/groups/create",
        json={"name": "Groupe interdit", "organism_id": str(ObjectId())},
    )
    assert reponse.status_code == 403, reponse.text


def test_admin_cree_dans_son_organisme(authenticated_client, org_id_str, doc_tracker):
    reponse = authenticated_client.post(
        "/groups/create",
        json={"name": "Groupe de son organisme", "organism_id": org_id_str},
    )
    assert reponse.status_code == 201, reponse.text
    doc_tracker.suivre_document("groupe", reponse.json()["_id"])


def test_superadmin_cree_dans_un_organisme(
    authenticated_superadmin_client, org_id_str, doc_tracker
):
    reponse = authenticated_superadmin_client.post(
        "/groups/create",
        json={"name": "Groupe créé par le SuperAdmin", "organism_id": org_id_str},
    )
    assert reponse.status_code == 201, reponse.text
    doc_tracker.suivre_document("groupe", reponse.json()["_id"])
