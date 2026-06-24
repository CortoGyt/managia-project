import io
from datetime import datetime
from bson import ObjectId


def test_csv_import_create_formateur_flow(client, mongo_access, headers_superadmin, doc_tracker):
    """
    Integration test for CSV import flow where a missing formateur is created
    and the import is re-run to successfully create élèves and the group.
    """
    # Prepare organisation in DB
    org = {
        "nom": "Test Org",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "created_at": datetime.utcnow()
    }
    res = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res.inserted_id)
    # Track inserted org for cleanup
    doc_tracker.track('organismes', res.inserted_id)

    # Ensure test users are not present
    formateur_email = "missing.formateur@example.com"
    eleve_email = "jean.eleve@example.com"
    mongo_access.users_collection.delete_many({"email": {"$in": [formateur_email, eleve_email]}})

    # Build CSV content with one group, one formateur (missing) and one eleve
    csv_content = (
        "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
        f"TEST-G1,DOE,John,{formateur_email},DUPONT,Jean,{eleve_email}\n"
    )

    # Upload for preview
    files = {"file": ("test.csv", csv_content, "text/csv")}
    resp = client.post("/api/users/import/process", headers=headers_superadmin, files=files)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data.get("success") is True
    preview = data.get("preview")
    assert isinstance(preview, list) and len(preview) >= 1

    # First confirm should report missing formateur error
    resp_confirm = client.post("/api/users/import/confirm", headers=headers_superadmin, json=preview)
    assert resp_confirm.status_code == 200, resp_confirm.text
    confirm_data = resp_confirm.json()
    assert confirm_data.get("success") is True
    # Expect at least one structured error about missing formateur
    errors = confirm_data.get("errors") or []
    error_messages = []
    for e in errors:
        if isinstance(e, dict):
            error_messages.append(str(e.get("error_message", "")))
        else:
            error_messages.append(str(e))
    assert any("Formateur does not exist" in msg for msg in error_messages), f"Expected missing formateur error, got {error_messages}"

    # Create the missing formateur directly in the database (bypass management API
    # which may enforce organization restrictions in some environments).
    formateur_doc = {
        "email": formateur_email,
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ObjectId(org_id),
        "created_at": datetime.utcnow(),
    }
    res_user = mongo_access.users_collection.insert_one(formateur_doc)
    doc_tracker.track('users', res_user.inserted_id)
    created_db = mongo_access.users_collection.find_one({"_id": res_user.inserted_id})
    assert created_db is not None

    # Re-run confirm with same preview - should succeed and create eleve and group
    resp_confirm2 = client.post("/api/users/import/confirm", headers=headers_superadmin, json=preview)
    assert resp_confirm2.status_code == 200, resp_confirm2.text
    confirm2 = resp_confirm2.json()
    assert confirm2.get("success") is True
    # The import should have created the user and the group. Email sending may
    # fail in CI (no mail provider or invalid keys) — accept mail-related errors.
    assert confirm2.get("users", 0) >= 1
    errors2 = confirm2.get("errors") or []
    non_mail_errors = []
    for e in errors2:
        msg = e.get("error_message", "") if isinstance(e, dict) else str(e)
        if "Mail" not in msg and "invite" not in msg and "send" not in msg:
            non_mail_errors.append(msg)
    assert not any(non_mail_errors), f"Unexpected non-mail errors: {non_mail_errors}"

    # Verify eleve exists in DB and belongs to the organisation
    eleve_db = mongo_access.users_collection.find_one({"email": eleve_email})
    assert eleve_db is not None
    assert str(eleve_db.get("organism_id")) == org_id
    doc_tracker.track('users', eleve_db.get('_id'))

    # Verify group was created/updated
    group = mongo_access.group_db.find_one({"nom_identifiant": "TEST-G1"})
    assert group is not None
    doc_tracker.track('group_db', group.get('_id'))
