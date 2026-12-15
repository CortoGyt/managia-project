"""Test d'intégration du flux d'import CSV avec création d'un formateur manquant."""

from datetime import datetime, timezone


def test_import_avec_creation_d_un_formateur_manquant(
    client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
):
    """
    L'aperçu est refusé tant que le formateur manque. Une fois le formateur créé, le même CSV
    passe l'aperçu, et la confirmation crée l'élève et le groupe dans l'organisme du formateur.
    """
    monkeypatch.delenv("MAIL_ENABLED", raising=False)
    org = {
        "nom": "Test Org",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "TESTORG",
        "created_at": datetime.now(timezone.utc)
    }
    res = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res.inserted_id)
    suivi_documents.suivre_document('organismes', res.inserted_id)

    formateur_email = "missing.formateur@example.com"
    eleve_email = "jean.eleve@example.com"
    mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, eleve_email]}})

    csv_content = (
        "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
        f"TEST-G1,DOE,John,{formateur_email},DUPONT,Jean,{eleve_email}\n"
    )

    # 1. Aperçu refusé : le formateur n'existe pas
    files = {"file": ("test.csv", csv_content, "text/csv")}
    resp = client.post("/users/import/process", headers=headers_superadmin, files=files)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["success"] is False
    assert data["formateurs_validation"]["total_missing_formateurs"] == 1

    # 2. Création du formateur directement en base, dans l'organisme de test
    res_user = mongo_access.utilisateurs_collection.insert_one({
        "email": formateur_email,
        "nom": "FORMATEUR",
        "prenom": "Test",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": res.inserted_id,
        "matricule": "TEST-XX-001",
        "created_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document('utilisateurs', res_user.inserted_id)

    # 3. Même CSV : l'aperçu passe (une ligne formateur, une ligne élève)
    files = {"file": ("test.csv", csv_content, "text/csv")}
    resp2 = client.post("/users/import/process", headers=headers_superadmin, files=files)
    assert resp2.status_code == 200, resp2.text
    data2 = resp2.json()
    assert data2["success"] is True
    preview = data2["preview"]
    assert len(preview) == 2, preview

    # 4. Confirmation : l'élève et le groupe sont créés dans l'organisme du formateur
    resp_confirm = client.post("/users/import/confirm", headers=headers_superadmin, json=preview)
    assert resp_confirm.status_code == 200, resp_confirm.text
    confirmation = resp_confirm.json()
    assert confirmation["success"] is True
    assert confirmation["users"] == 1
    assert confirmation["errors"] == []

    eleve_db = mongo_access.utilisateurs_collection.find_one({"email": eleve_email})
    assert eleve_db is not None
    suivi_documents.suivre_document('utilisateurs', eleve_db['_id'])
    assert str(eleve_db["organism_id"]) == org_id

    groupe = mongo_access.group_db.find_one({"name": "TEST-G1"})
    assert groupe is not None
    suivi_documents.suivre_document('groupe', groupe['_id'])
    assert groupe["organism_id"] == org_id
    assert len(groupe["membres"]) == 2
