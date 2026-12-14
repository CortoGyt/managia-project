"""POST /groups/create : cloisonnement par organisme (nécessite la base de test)."""

from bson import ObjectId


def test_admin_ne_cree_pas_dans_un_autre_organisme(client_authentifie):
    reponse = client_authentifie.post(
        "/groups/create",
        json={"name": "Groupe interdit", "organism_id": str(ObjectId())},
    )
    assert reponse.status_code == 403, reponse.text


def test_admin_et_superadmin_creent_dans_l_organisme_indique(
    client_authentifie, client_superadmin_authentifie, org_id_str, suivi_documents
):
    # L'Admin crée dans son propre organisme
    reponse = client_authentifie.post(
        "/groups/create",
        json={"name": "Groupe de son organisme", "organism_id": org_id_str},
    )
    assert reponse.status_code == 201, reponse.text
    suivi_documents.suivre_document("groupe", reponse.json()["_id"])
    assert reponse.json()["name"] == "Groupe de son organisme"
    assert reponse.json()["organism_id"] == org_id_str

    # Le SuperAdmin crée dans l'organisme qu'il indique
    reponse = client_superadmin_authentifie.post(
        "/groups/create",
        json={"name": "Groupe créé par le SuperAdmin", "organism_id": org_id_str},
    )
    assert reponse.status_code == 201, reponse.text
    suivi_documents.suivre_document("groupe", reponse.json()["_id"])
    assert reponse.json()["name"] == "Groupe créé par le SuperAdmin"
    assert reponse.json()["organism_id"] == org_id_str
