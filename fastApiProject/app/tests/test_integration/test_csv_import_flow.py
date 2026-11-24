"""Test d'intégration du flux d'import CSV avec création d'un formateur manquant."""

from datetime import datetime, timezone

from bson import ObjectId


def test_import_avec_creation_d_un_formateur_manquant(client, mongo_access, headers_superadmin, suivi_documents):
    """
    Test d'intégration pour le flux d'import CSV où un formateur manquant est
    créé, puis l'import est relancé pour créer avec succès les élèves et le groupe.
    """
    # Préparation de l'organisme en base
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
    # Suivi de l'organisme inséré pour le nettoyage
    suivi_documents.suivre_document('organismes', res.inserted_id)

    # Garantit que les utilisateurs de test ne sont pas présents
    formateur_email = "missing.formateur@example.com"
    eleve_email = "jean.eleve@example.com"
    mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, eleve_email]}})

    # Construction du contenu CSV avec un groupe, un formateur (manquant) et un élève
    csv_content = (
        "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
        f"TEST-G1,DOE,John,{formateur_email},DUPONT,Jean,{eleve_email}\n"
    )

    # Envoi pour aperçu - on attend un échec de validation (formateur manquant)
    files = {"file": ("test.csv", csv_content, "text/csv")}
    resp = client.post("/users/import/process", headers=headers_superadmin, files=files)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    # Doit échouer à la validation car le formateur n'existe pas
    assert data.get("success") is False
    validation_report = data.get("formateurs_validation")
    assert validation_report is not None
    assert validation_report.get("total_missing_formateurs", 0) >= 1

    # Création du formateur manquant directement en base (contourne l'API de gestion
    # qui peut appliquer des restrictions d'organisme selon l'environnement).
    formateur_doc = {
        "email": formateur_email,
        "nom": "FORMATEUR",
        "prenom": "Test",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ObjectId(org_id),
        "matricule": "TEST-XX-001",
        "created_at": datetime.now(timezone.utc),
    }
    res_user = mongo_access.utilisateurs_collection.insert_one(formateur_doc)
    suivi_documents.suivre_document('utilisateurs', res_user.inserted_id)
    created_db = mongo_access.utilisateurs_collection.find_one({"_id": res_user.inserted_id})
    assert created_db is not None

    # Renvoi du CSV pour aperçu maintenant que le formateur existe
    files = {"file": ("test.csv", csv_content, "text/csv")}
    resp2 = client.post("/users/import/process", headers=headers_superadmin, files=files)
    assert resp2.status_code == 200, resp2.text
    data2 = resp2.json()
    # Doit réussir maintenant que le formateur existe
    assert data2.get("success") is True
    preview = data2.get("preview")
    assert isinstance(preview, list) and len(preview) >= 1

    # Confirmation de l'import avec l'aperçu valide - doit réussir et créer l'élève et le groupe
    resp_confirm2 = client.post("/users/import/confirm", headers=headers_superadmin, json=preview)
    assert resp_confirm2.status_code == 200, resp_confirm2.text
    confirm2 = resp_confirm2.json()
    assert confirm2.get("success") is True
    # L'import devrait avoir créé l'utilisateur et le groupe. L'envoi de mail peut
    # échouer en CI (pas de fournisseur de mail ou clés invalides) : on accepte
    # les erreurs liées au mail.
    assert confirm2.get("users", 0) >= 1
    errors2 = confirm2.get("errors") or []
    non_mail_errors = []
    for e in errors2:
        msg = e.get("error_message", "") if isinstance(e, dict) else str(e)
        if "Mail" not in msg and "invite" not in msg and "send" not in msg:
            non_mail_errors.append(msg)
    found_non_mail_error = False
    for err in non_mail_errors:
        found_non_mail_error = True
        break
    assert not found_non_mail_error, f"Erreurs inattendues non liées au mail : {non_mail_errors}"

    # Vérifie que l'élève existe en base et appartient à l'organisme
    eleve_db = mongo_access.utilisateurs_collection.find_one({"email": eleve_email})
    assert eleve_db is not None
    assert str(eleve_db.get("organism_id")) == org_id
    suivi_documents.suivre_document('utilisateurs', eleve_db.get('_id'))

    # Vérifie que le groupe a été créé/mis à jour
    group = mongo_access.group_db.find_one({"name": "TEST-G1"})
    assert group is not None
    suivi_documents.suivre_document('groupe', group.get('_id'))
