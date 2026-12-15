"""
Un ancien compte dont prenom et nom valent null ne casse pas l'API et n'est pas omis des listes.
"""

from datetime import datetime, timezone


def test_un_utilisateur_historique_sans_prenom_ni_nom_ne_casse_rien(
    client, mongo_access, headers_superadmin, suivi_documents, db_organisme_factory
):
    organisme = db_organisme_factory(org_code="NULLNM")
    email = "legacy.null.names@example.com"
    resultat = mongo_access.utilisateurs_collection.insert_one({
        "email": email,
        "prenom": None,
        "nom": None,
        "organism_id": organisme["_id"],
        "roles": ["Formateur"],
        "matricule": "NULLNM-NN-001",
        "hashed_password": "PENDING",  # pragma: allowlist secret
        "is_active": True,
        "is_configured": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document("utilisateurs", resultat.inserted_id)

    lecture = client.get(f"/users/management/user/{email}", headers=headers_superadmin)
    assert lecture.status_code == 200, lecture.text
    assert lecture.json()["prenom"] is None
    assert lecture.json()["nom"] is None
    assert lecture.json()["matricule"] == "NULLNM-NN-001"

    liste = client.get("/users/management/accessible", headers=headers_superadmin)
    assert liste.status_code == 200, liste.text
    entree = None
    for utilisateur in liste.json():
        if utilisateur["email"] == email:
            entree = utilisateur
    assert entree is not None, f"{email} absent de la liste"
    assert entree["prenom"] is None
    assert entree["nom"] is None
    assert entree["matricule"] == "NULLNM-NN-001"
