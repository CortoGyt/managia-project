"""
Tests d'intégration : DELETE /organismes/{id} refuse la suppression d'un organisme qui contient encore
des utilisateurs (hors Admin), des groupes ou des sessions, et l'accepte quand il ne reste que son admin.
"""

from datetime import datetime, timezone


class TestSuppressionOrganismeDependances:
    def test_organisme_avec_un_forme_est_refuse_puis_supprime_une_fois_vide(
        self, client, mongo_access, fabrique_utilisateur_en_base, db_organisme_factory, headers_superadmin
    ):
        org = db_organisme_factory(org_code="DELDEP1")
        forme = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        refus = client.delete(f"/organismes/{org['_id']}", headers=headers_superadmin)
        assert refus.status_code == 409, refus.text
        assert "1 utilisateur(s)" in refus.json()["detail"]
        assert mongo_access.organismes_collection.find_one({"_id": org["_id"]}) is not None

        mongo_access.utilisateurs_collection.delete_one({"_id": forme["_id"]})

        succes = client.delete(f"/organismes/{org['_id']}", headers=headers_superadmin)
        assert succes.status_code == 200, succes.text
        assert mongo_access.organismes_collection.find_one({"_id": org["_id"]}) is None

    def test_organisme_avec_uniquement_son_admin_peut_etre_supprime(
        self, client, mongo_access, fabrique_utilisateur_en_base, db_organisme_factory, headers_superadmin
    ):
        org = db_organisme_factory(org_code="DELDEP2")
        fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])

        reponse = client.delete(f"/organismes/{org['_id']}", headers=headers_superadmin)

        assert reponse.status_code == 200, reponse.text
        assert mongo_access.organismes_collection.find_one({"_id": org["_id"]}) is None

    def test_organisme_avec_un_groupe_est_refuse(
        self, client, db_organisme_factory, fabrique_groupe_en_base, headers_superadmin
    ):
        org = db_organisme_factory(org_code="DELDEP3")
        fabrique_groupe_en_base(organism_id=str(org["_id"]))

        reponse = client.delete(f"/organismes/{org['_id']}", headers=headers_superadmin)

        assert reponse.status_code == 409, reponse.text
        assert "1 groupe(s)" in reponse.json()["detail"]

    def test_organisme_avec_une_session_est_refuse(
        self, client, mongo_access, db_organisme_factory, suivi_documents, headers_superadmin
    ):
        org = db_organisme_factory(org_code="DELDEP4")
        res = mongo_access.sessions_collection.insert_one({
            "session_name": "Session orpheline",
            "organization_id": str(org["_id"]),
            "created_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("sessions", res.inserted_id)

        reponse = client.delete(f"/organismes/{org['_id']}", headers=headers_superadmin)

        assert reponse.status_code == 409, reponse.text
        assert "1 session(s)" in reponse.json()["detail"]
