"""
Tests d'intégration de cas limites sur les comptes et les organismes : /users/register passe par les
contrôles de la création gérée, promotion en Admin sans organisme existant refusée avant tout changement,
lecture d'un compte par un Admin sans organisme, templates comptés à la suppression d'un organisme.
"""

from datetime import datetime, timedelta, timezone

from app.auth.oauth2 import creer_token_acces
from app.tests.conftest import suivre_utilisateurs_par_email
from bson import ObjectId


def _entetes(email: str) -> dict:
    jeton = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {jeton}"}


class TestInscriptionParLeSuperAdmin:
    def test_un_admin_inscrit_entre_dans_la_liste_de_son_organisme(
        self, client, mongo_access, suivi_documents, db_organisme_factory, headers_superadmin
    ):
        org = db_organisme_factory(org_code="LIMREG1")
        email = "admin.register.liste@test.com"

        reponse = client.post(
            "/users/register",
            headers=headers_superadmin,
            json={"email": email, "prenom": "Alice", "nom": "Register", "organism_id": str(org["_id"]), "roles": ["Admin"]},
        )
        suivre_utilisateurs_par_email(mongo_access, suivi_documents, [email])

        assert reponse.status_code == 200, reponse.text
        compte = mongo_access.utilisateurs_collection.find_one({"email": email})
        organisme = mongo_access.organismes_collection.find_one({"_id": org["_id"]})
        assert str(compte["_id"]) in organisme.get("admin_ids", [])

    def test_un_organisme_inexistant_est_refuse(self, client, mongo_access, suivi_documents, headers_superadmin):
        email = "register.organisme.inconnu@test.com"

        reponse = client.post(
            "/users/register",
            headers=headers_superadmin,
            json={"email": email, "prenom": "Bob", "nom": "Inconnu", "organism_id": str(ObjectId()), "roles": ["Formé"]},
        )
        suivre_utilisateurs_par_email(mongo_access, suivi_documents, [email])

        assert reponse.status_code == 400, reponse.text
        assert mongo_access.utilisateurs_collection.find_one({"email": email}) is None


class TestPromotionAdminSansOrganismeExistant:
    def test_un_organisme_supprime_bloque_la_promotion_avant_tout_changement(
        self, client, mongo_access, fabrique_utilisateur_en_base, headers_superadmin
    ):
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=ObjectId())

        reponse = client.put(
            f"/users/management/update/{formateur['email']}", headers=headers_superadmin, json={"roles": ["Admin"]}
        )

        assert reponse.status_code == 409, reponse.text
        assert "organisme existant" in reponse.json()["detail"]
        assert mongo_access.utilisateurs_collection.find_one({"_id": formateur["_id"]})["roles"] == ["Formateur"]


class TestLectureParUnAdminSansOrganisme:
    def test_ne_lit_pas_un_superadmin(self, client, fabrique_utilisateur_en_base):
        admin = fabrique_utilisateur_en_base(roles=["Admin"])
        superadmin = fabrique_utilisateur_en_base(roles=["SuperAdmin"])

        reponse = client.get(f"/users/management/user/{superadmin['email']}", headers=_entetes(admin["email"]))

        assert reponse.status_code == 403, reponse.text

    def test_lit_son_propre_compte(self, client, fabrique_utilisateur_en_base):
        admin = fabrique_utilisateur_en_base(roles=["Admin"])

        reponse = client.get(f"/users/management/user/{admin['email']}", headers=_entetes(admin["email"]))

        assert reponse.status_code == 200, reponse.text


class TestSuppressionOrganismeAvecTemplate:
    def test_un_template_bloque_la_suppression(self, client, mongo_access, suivi_documents, db_organisme_factory, headers_superadmin):
        org = db_organisme_factory(org_code="LIMTPL1")
        resultat = mongo_access.session_templates_collection.insert_one(
            {"name": "Template à garder", "organization_id": str(org["_id"]), "created_at": datetime.now(timezone.utc)}
        )
        suivi_documents.suivre_document("session_templates", resultat.inserted_id)

        reponse = client.delete(f"/organismes/{org['_id']}", headers=headers_superadmin)

        assert reponse.status_code == 409, reponse.text
        assert "1 template(s) de session" in reponse.json()["detail"]
        assert mongo_access.organismes_collection.find_one({"_id": org["_id"]}) is not None
