"""
Tests d'intégration : membres du groupe créé ou mis à jour par l'import CSV.

- Un email de formé en double dans un même CSV ne donne qu'un seul compte et un seul membre.
- Un formé qui existe déjà dans un autre organisme que celui du formateur est refusé :
  il n'entre pas dans le groupe et l'erreur figure dans le rapport de l'import.
"""

from datetime import datetime, timezone

from bson import ObjectId

ENTETE_CSV = "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail"


def _creer_organisme(mongo_access, suivi_documents, org_code):
    organisme = {
        "nom": f"Org {org_code}",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": f"contact@{org_code.lower()}.com",
        "org_code": org_code,
        "created_at": datetime.now(timezone.utc),
    }
    resultat = mongo_access.organismes_collection.insert_one(organisme)
    suivi_documents.suivre_document("organismes", resultat.inserted_id)
    return resultat.inserted_id


def _creer_utilisateur(mongo_access, suivi_documents, email, roles, organism_id, matricule):
    utilisateur = {
        "email": email,
        "nom": "TEST",
        "prenom": "Import",
        "roles": roles,
        "is_active": True,
        "organism_id": ObjectId(organism_id),
        "matricule": matricule,
        "created_at": datetime.now(timezone.utc),
    }
    resultat = mongo_access.utilisateurs_collection.insert_one(utilisateur)
    suivi_documents.suivre_document("utilisateurs", resultat.inserted_id)
    return resultat.inserted_id


def _importer(client, headers, lignes):
    contenu = ENTETE_CSV + "\n" + "\n".join(lignes) + "\n"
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


def _groupe(mongo_access, suivi_documents, nom, organism_id):
    groupe = mongo_access.group_db.find_one({"name": nom, "organism_id": str(organism_id)})
    assert groupe is not None, f"Groupe {nom} introuvable"
    suivi_documents.suivre_document("groupe", groupe["_id"])
    return groupe


class TestMembresDuGroupeImporte:
    def test_un_email_en_double_ne_donne_qu_un_membre(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        formateur_email = "formateur.doublon@example.com"
        eleve_email = "eleve.doublon@example.com"
        mongo_access.utilisateurs_collection.delete_many({"email": {"$in": [formateur_email, eleve_email]}})
        org_id = _creer_organisme(mongo_access, suivi_documents, "MBRDOUBLON")
        formateur_id = _creer_utilisateur(
            mongo_access, suivi_documents, formateur_email, ["Formateur"], org_id, "MBRDOUBLON-F-001"
        )

        resultat = _importer(client, headers_superadmin, [
            f"MBR-DOUBLON,TEST,Import,{formateur_email},DUPONT,Jean,{eleve_email}",
            f"MBR-DOUBLON,TEST,Import,{formateur_email},DUPONT,Jean,{eleve_email}",
        ])
        eleve = mongo_access.utilisateurs_collection.find_one({"email": eleve_email})
        assert eleve is not None
        suivi_documents.suivre_document("utilisateurs", eleve["_id"])

        assert resultat["users"] == 1
        assert mongo_access.utilisateurs_collection.count_documents({"email": eleve_email}) == 1
        groupe = _groupe(mongo_access, suivi_documents, "MBR-DOUBLON", org_id)
        assert sorted(groupe["membres"]) == sorted([str(formateur_id), str(eleve["_id"])])

    def test_un_forme_d_un_autre_organisme_est_refuse(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        formateur_email = "formateur.autreorg@example.com"
        autre_email = "forme.autreorg@example.com"
        nouveau_email = "forme.memeorg@example.com"
        mongo_access.utilisateurs_collection.delete_many(
            {"email": {"$in": [formateur_email, autre_email, nouveau_email]}}
        )
        org_formateur = _creer_organisme(mongo_access, suivi_documents, "MBRORGA")
        autre_org = _creer_organisme(mongo_access, suivi_documents, "MBRORGB")
        formateur_id = _creer_utilisateur(
            mongo_access, suivi_documents, formateur_email, ["Formateur"], org_formateur, "MBRORGA-F-001"
        )
        autre_id = _creer_utilisateur(
            mongo_access, suivi_documents, autre_email, ["Formé"], autre_org, "MBRORGB-E-001"
        )

        resultat = _importer(client, headers_superadmin, [
            f"MBR-AUTRE-ORG,TEST,Import,{formateur_email},AUTRE,Org,{autre_email}",
            f"MBR-AUTRE-ORG,TEST,Import,{formateur_email},MEME,Org,{nouveau_email}",
        ])
        nouveau = mongo_access.utilisateurs_collection.find_one({"email": nouveau_email})
        assert nouveau is not None
        suivi_documents.suivre_document("utilisateurs", nouveau["_id"])

        messages = []
        for erreur in resultat["errors"]:
            messages.append(erreur["error_message"])
        assert "Le formé appartient à un autre organisme" in messages

        groupe = _groupe(mongo_access, suivi_documents, "MBR-AUTRE-ORG", org_formateur)
        assert str(autre_id) not in groupe["membres"]
        assert sorted(groupe["membres"]) == sorted([str(formateur_id), str(nouveau["_id"])])

        # Le compte de l'autre organisme n'est pas modifié
        autre = mongo_access.utilisateurs_collection.find_one({"_id": autre_id})
        assert autre["organism_id"] == ObjectId(autre_org)
