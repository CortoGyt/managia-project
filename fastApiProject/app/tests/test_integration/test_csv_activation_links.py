"""
Tests d'intégration : liens d'activation remis à l'admin après un import CSV.

Sans domaine d'envoi vérifié (MAIL_ENABLED désactivé), les formés créés par l'import ne
reçoivent aucun mail. La réponse de POST /users/import/confirm renvoie alors un
`activation_links` (un lien par formé créé) que l'admin transmet lui-même. Avec
MAIL_ENABLED=true, les liens partent par mail et `activation_links` reste vide.
"""

from datetime import datetime, timezone

from app.services.mailer import DryRunMailer
from bson import ObjectId

PREFIXE_LIEN = "/sign-up?session_token="


def _preparer_organisme_et_formateur(mongo_access, suivi_documents, org_code, formateur_email):
    org = {
        "nom": f"Org {org_code}",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": f"contact@{org_code.lower()}.com",
        "org_code": org_code,
        "created_at": datetime.now(timezone.utc),
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    suivi_documents.suivre_document("organismes", res_org.inserted_id)

    formateur = {
        "email": formateur_email,
        "nom": "FORMATEUR",
        "prenom": "Test",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ObjectId(res_org.inserted_id),
        "matricule": f"{org_code}-F-001",
        "created_at": datetime.now(timezone.utc),
    }
    res_user = mongo_access.utilisateurs_collection.insert_one(formateur)
    suivi_documents.suivre_document("utilisateurs", res_user.inserted_id)
    return res_org.inserted_id


def _importer(client, headers, groupe, formateur_email, eleves):
    lignes = ["Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail"]
    for nom, prenom, email in eleves:
        lignes.append(f"{groupe},FORMATEUR,Test,{formateur_email},{nom},{prenom},{email}")
    contenu = "\n".join(lignes) + "\n"

    apercu = client.post(
        "/users/import/process",
        headers=headers,
        files={"file": ("import.csv", contenu, "text/csv")},
    )
    assert apercu.status_code == 200, apercu.text
    assert apercu.json().get("success") is True, apercu.text

    confirmation = client.post("/users/import/confirm", headers=headers, json=apercu.json()["preview"])
    assert confirmation.status_code == 200, confirmation.text
    return confirmation.json()


def _suivre_formes(mongo_access, suivi_documents, emails):
    for email in emails:
        doc = mongo_access.utilisateurs_collection.find_one({"email": email})
        if doc:
            suivi_documents.suivre_document("utilisateurs", doc["_id"])
    groupes = mongo_access.group_db.find({})
    for groupe in groupes:
        if str(groupe.get("name", "")).startswith("ACTCSV"):
            suivi_documents.suivre_document("groupe", groupe["_id"])


class TestLiensDActivationDeLImportCsv:
    def test_import_renvoie_un_lien_par_eleve_cree_si_mail_desactive(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        formateur_email = "formateur.actcsv1@example.com"
        emails = ["eleve1.actcsv1@example.com", "eleve2.actcsv1@example.com"]
        mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, *emails]}})
        _preparer_organisme_et_formateur(mongo_access, suivi_documents, "ACTCSV1", formateur_email)

        resultat = _importer(
            client,
            headers_superadmin,
            "ACTCSV-G1",
            formateur_email,
            [("DUPONT", "Jean", emails[0]), ("MOREAU", "Sophie", emails[1])],
        )
        _suivre_formes(mongo_access, suivi_documents, emails)

        assert resultat["users"] == 2
        assert resultat["emails_sent"] == 0
        liens = resultat["activation_links"]
        assert len(liens) == 2

        emails_renvoyes = []
        for lien in liens:
            emails_renvoyes.append(lien["email"])
            assert lien["activation_path"].startswith(PREFIXE_LIEN)
        assert sorted(emails_renvoyes) == sorted(emails)

    def test_import_sans_lien_pour_un_eleve_existant(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        formateur_email = "formateur.actcsv2@example.com"
        existant = "existant.actcsv2@example.com"
        nouveau = "nouveau.actcsv2@example.com"
        mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, existant, nouveau]}})
        org_id = _preparer_organisme_et_formateur(mongo_access, suivi_documents, "ACTCSV2", formateur_email)

        res_existant = mongo_access.utilisateurs_collection.insert_one({
            "email": existant,
            "nom": "EXISTANT",
            "prenom": "Deja",
            "roles": ["Formé"],
            "is_active": True,
            "organism_id": ObjectId(org_id),
            "matricule": "ACTCSV2-E-001",
            "created_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("utilisateurs", res_existant.inserted_id)

        resultat = _importer(
            client,
            headers_superadmin,
            "ACTCSV-G2",
            formateur_email,
            [("EXISTANT", "Deja", existant), ("NOUVEAU", "Tout", nouveau)],
        )
        _suivre_formes(mongo_access, suivi_documents, [nouveau])

        assert resultat["users"] == 1
        emails_renvoyes = []
        for lien in resultat["activation_links"]:
            emails_renvoyes.append(lien["email"])
        assert emails_renvoyes == [nouveau]

    def test_import_sans_lien_si_mail_active(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.setenv("MAIL_ENABLED", "true")
        # Évite toute écriture disque ou appel réseau : seul le contrat de réponse est testé.
        monkeypatch.setattr(DryRunMailer, "send_email", lambda self, **kwargs: {})
        formateur_email = "formateur.actcsv3@example.com"
        eleve = "eleve.actcsv3@example.com"
        mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, eleve]}})
        _preparer_organisme_et_formateur(mongo_access, suivi_documents, "ACTCSV3", formateur_email)

        resultat = _importer(
            client,
            headers_superadmin,
            "ACTCSV-G3",
            formateur_email,
            [("DUPONT", "Jean", eleve)],
        )
        _suivre_formes(mongo_access, suivi_documents, [eleve])

        assert resultat["users"] == 1
        assert resultat["activation_links"] == []
        assert resultat["emails_sent"] == 1

    def test_import_ne_compte_pas_le_mail_si_l_envoi_echoue(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.setenv("MAIL_ENABLED", "true")

        def echec(self, **kwargs):
            raise RuntimeError("fournisseur indisponible")

        monkeypatch.setattr(DryRunMailer, "send_email", echec)
        formateur_email = "formateur.actcsv4@example.com"
        eleve = "eleve.actcsv4@example.com"
        mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, eleve]}})
        _preparer_organisme_et_formateur(mongo_access, suivi_documents, "ACTCSV4", formateur_email)

        resultat = _importer(
            client,
            headers_superadmin,
            "ACTCSV-G4",
            formateur_email,
            [("DUPONT", "Jean", eleve)],
        )
        _suivre_formes(mongo_access, suivi_documents, [eleve])

        # L'échec d'envoi ne bloque pas l'import et n'est pas compté comme un mail envoyé
        assert resultat["users"] == 1
        assert resultat["emails_sent"] == 0
