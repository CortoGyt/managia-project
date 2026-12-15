"""
Tests d'intégration : réimport d'un groupe existant et rôle du compte désigné comme formateur.

- Réimporter un fichier sur un groupe existant AJOUTE ses membres : personne n'est retiré.
- Formateur_mail doit désigner un compte Formateur : refusé à l'aperçu (motif not_formateur)
  et à la confirmation.
- Un formé déjà créé mais absent du cache (cas de la reprise sans transaction) est rattaché au groupe.
- Le drapeau success est faux dès qu'une erreur est signalée.
"""

from datetime import datetime, timezone

from app.services.csv_service import CsvService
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
    mongo_access.utilisateurs_collection.delete_many({"email": email})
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


def _apercu(client, headers, lignes):
    contenu = ENTETE_CSV + "\n" + "\n".join(lignes) + "\n"
    reponse = client.post(
        "/users/import/process",
        headers=headers,
        files={"file": ("import.csv", contenu, "text/csv")},
    )
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def _suivre_par_email(mongo_access, suivi_documents, email):
    compte = mongo_access.utilisateurs_collection.find_one({"email": email})
    assert compte is not None, f"Compte {email} introuvable"
    suivi_documents.suivre_document("utilisateurs", compte["_id"])
    return compte


class TestReimportDuGroupe:
    def test_un_reimport_ajoute_sans_retirer_personne(
        self, client, monkeypatch, mongo_access, headers_superadmin, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        formateur_email = "formateur.reimport@example.com"
        manuel_email = "forme.manuel.reimport@example.com"
        nouveau_email = "forme.nouveau.reimport@example.com"
        mongo_access.utilisateurs_collection.delete_many({"email": nouveau_email})
        org_id = _creer_organisme(mongo_access, suivi_documents, "REIMPORT")
        formateur_id = _creer_utilisateur(
            mongo_access, suivi_documents, formateur_email, ["Formateur"], org_id, "REIMPORT-F-001"
        )
        manuel_id = _creer_utilisateur(
            mongo_access, suivi_documents, manuel_email, ["Formé"], org_id, "REIMPORT-E-001"
        )
        groupe_id = mongo_access.group_db.insert_one({
            "name": "REIMPORT-GROUPE",
            "organism_id": str(org_id),
            "membres": [str(formateur_id), str(manuel_id)],
            "created_at": datetime.now(timezone.utc),
        }).inserted_id
        suivi_documents.suivre_document("groupe", groupe_id)

        apercu = _apercu(client, headers_superadmin, [
            f"REIMPORT-GROUPE,TEST,Import,{formateur_email},NOUVEAU,Forme,{nouveau_email}",
        ])
        assert apercu["success"] is True, apercu
        confirmation = client.post("/users/import/confirm", headers=headers_superadmin, json=apercu["preview"])
        assert confirmation.status_code == 200, confirmation.text
        nouveau = _suivre_par_email(mongo_access, suivi_documents, nouveau_email)

        resultat = confirmation.json()
        assert resultat["success"] is True, resultat
        assert resultat["groups"] == 0, "Le groupe existait : il est mis à jour, pas créé"

        groupe = mongo_access.group_db.find_one({"_id": groupe_id})
        assert sorted(groupe["membres"]) == sorted([str(formateur_id), str(manuel_id), str(nouveau["_id"])])


class TestRoleDuFormateur:
    def test_l_apercu_refuse_un_compte_qui_n_est_pas_formateur(
        self, client, mongo_access, headers_superadmin, suivi_documents
    ):
        faux_formateur = "forme.commeformateur@example.com"
        org_id = _creer_organisme(mongo_access, suivi_documents, "ROLEAPERCU")
        _creer_utilisateur(mongo_access, suivi_documents, faux_formateur, ["Formé"], org_id, "ROLEAPERCU-E-001")

        apercu = _apercu(client, headers_superadmin, [
            f"ROLE-APERCU,TEST,Import,{faux_formateur},ELEVE,Un,eleve.roleapercu@example.com",
        ])

        assert apercu["success"] is False
        assert apercu["preview"] == []
        refuses = apercu["formateurs_validation"]["missing_formateurs"]
        refus = []
        for r in refuses:
            refus.append((r["formateur_email"], r["reason"]))
        assert refus == [(faux_formateur, "not_formateur")]

    def test_la_confirmation_refuse_un_compte_qui_n_est_pas_formateur(
        self, mongo_access, suivi_documents
    ):
        faux_formateur = "admin.commeformateur@example.com"
        eleve_email = "eleve.roleconfirm@example.com"
        mongo_access.utilisateurs_collection.delete_many({"email": eleve_email})
        org_id = _creer_organisme(mongo_access, suivi_documents, "ROLECONF")
        _creer_utilisateur(mongo_access, suivi_documents, faux_formateur, ["Admin"], org_id, "ROLECONF-A-001")

        lignes = [
            {"Groupe": "ROLE-CONFIRM", "Formateur_mail": faux_formateur, "type": "formateur"},
            {"Groupe": "ROLE-CONFIRM", "Eleve_Mail": eleve_email, "Eleve_NOM": "ELEVE", "Eleve_Prenom": "Un", "type": "eleve"},
        ]
        resultat = CsvService().confirmer_import(lignes)

        assert resultat.success is False
        messages = []
        for e in resultat.errors:
            messages.append(e.error_message)
        assert messages == ["Ce compte n'a pas le rôle Formateur"]
        assert mongo_access.group_db.find_one({"name": "ROLE-CONFIRM"}) is None
        assert mongo_access.utilisateurs_collection.find_one({"email": eleve_email}) is None


class TestFormeDejaCree:
    def test_un_forme_absent_du_cache_mais_du_meme_organisme_est_rattache(
        self, mongo_access, suivi_documents
    ):
        """Cas de la reprise sans transaction : le formé existe en base mais pas dans le cache."""
        eleve_email = "eleve.horscache@example.com"
        org_id = _creer_organisme(mongo_access, suivi_documents, "HORSCACHE")
        eleve_id = _creer_utilisateur(mongo_access, suivi_documents, eleve_email, ["Formé"], org_id, "HORSCACHE-E-001")

        summary = {"users": 0, "groups": 0, "errors": [], "emails_sent": 0, "activation_links": []}
        cache = {}
        service = CsvService()
        identifiant = service._trouver_ou_creer_eleve(
            {"Eleve_Mail": eleve_email}, "HORSCACHE", str(org_id),
            mongo_access.utilisateurs_collection, cache, summary, None,
        )

        assert identifiant == eleve_id
        assert summary["errors"] == []
        assert summary["users"] == 0
        assert eleve_email in cache

    def test_un_forme_absent_du_cache_d_un_autre_organisme_reste_refuse(
        self, mongo_access, suivi_documents
    ):
        eleve_email = "eleve.horscache.autre@example.com"
        org_id = _creer_organisme(mongo_access, suivi_documents, "HORSCACHEA")
        autre_org = _creer_organisme(mongo_access, suivi_documents, "HORSCACHEB")
        _creer_utilisateur(mongo_access, suivi_documents, eleve_email, ["Formé"], autre_org, "HORSCACHEB-E-001")

        summary = {"users": 0, "groups": 0, "errors": [], "emails_sent": 0, "activation_links": []}
        identifiant = CsvService()._trouver_ou_creer_eleve(
            {"Eleve_Mail": eleve_email}, "HORSCACHE", str(org_id),
            mongo_access.utilisateurs_collection, {}, summary, None,
        )

        assert identifiant is None
        messages = []
        for e in summary["errors"]:
            messages.append(e.error_message)
        assert messages == ["Le formé appartient à un autre organisme"]
