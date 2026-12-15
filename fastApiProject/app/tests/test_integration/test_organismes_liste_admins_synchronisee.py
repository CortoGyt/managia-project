"""
Tests d'intégration : la liste des administrateurs d'un organisme (admin_ids) suit les comptes Admin
gérés depuis /users (création, changement de rôle, suppression).
"""

from app.tests.conftest import suivre_utilisateurs_par_email


def _liste_des_admins(mongo_access, org_id):
    """Liste admin_ids de l'organisme telle qu'enregistrée en base."""
    return mongo_access.organismes_collection.find_one({"_id": org_id}).get("admin_ids", [])


class TestListeDesAdminsSynchronisee:
    def test_creer_un_admin_dans_users_l_ajoute_a_la_liste_de_son_organisme(
        self, client, mongo_access, suivi_documents, db_organisme_factory, headers_superadmin
    ):
        org = db_organisme_factory(org_code="LISTEADM1")
        email = "admin.cree.liste@test.com"

        reponse = client.post(
            "/users/management/create",
            headers=headers_superadmin,
            json={
                "email": email,
                "prenom": "Alice",
                "nom": "Liste",
                "organism_id": str(org["_id"]),
                "roles": ["Admin"],
            },
        )
        suivre_utilisateurs_par_email(mongo_access, suivi_documents, [email])

        assert reponse.status_code == 201, reponse.text
        compte = mongo_access.utilisateurs_collection.find_one({"email": email})
        assert _liste_des_admins(mongo_access, org["_id"]) == [str(compte["_id"])]

    def test_promouvoir_un_formateur_admin_l_ajoute_a_la_liste(
        self, client, mongo_access, db_organisme_factory, fabrique_utilisateur_en_base, headers_superadmin
    ):
        org = db_organisme_factory(org_code="LISTEADM2")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])

        reponse = client.put(
            f"/users/management/update/{formateur['email']}",
            headers=headers_superadmin,
            json={"roles": ["Admin"]},
        )

        assert reponse.status_code == 200, reponse.text
        assert _liste_des_admins(mongo_access, org["_id"]) == [str(formateur["_id"])]

    def test_retrograder_un_admin_le_retire_de_la_liste_sans_effacer_son_organisme(
        self, client, mongo_access, db_organisme_factory, fabrique_utilisateur_en_base, headers_superadmin
    ):
        org = db_organisme_factory(org_code="LISTEADM3")
        premier = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        second = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        mongo_access.organismes_collection.update_one(
            {"_id": org["_id"]},
            {"$set": {"admin_ids": [str(premier["_id"]), str(second["_id"])], "primary_admin_id": str(premier["_id"])}},
        )

        reponse = client.put(
            f"/users/management/update/{second['email']}",
            headers=headers_superadmin,
            json={"roles": ["Formateur"]},
        )

        assert reponse.status_code == 200, reponse.text
        assert _liste_des_admins(mongo_access, org["_id"]) == [str(premier["_id"])]
        compte = mongo_access.utilisateurs_collection.find_one({"_id": second["_id"]})
        assert compte["organism_id"] == org["_id"]

    def test_retrograder_un_admin_absent_de_la_liste_est_accepte(
        self, client, mongo_access, db_organisme_factory, fabrique_utilisateur_en_base, headers_superadmin
    ):
        org = db_organisme_factory(org_code="LISTEADM4")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])

        reponse = client.put(
            f"/users/management/update/{admin['email']}",
            headers=headers_superadmin,
            json={"roles": ["Formateur"]},
        )

        assert reponse.status_code == 200, reponse.text
        compte = mongo_access.utilisateurs_collection.find_one({"_id": admin["_id"]})
        assert compte["roles"] == ["Formateur"]
        assert compte["organism_id"] == org["_id"]

    def test_supprimer_un_admin_absent_de_la_liste_est_accepte(
        self, client, mongo_access, db_organisme_factory, fabrique_utilisateur_en_base, headers_superadmin
    ):
        org = db_organisme_factory(org_code="LISTEADM5")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])

        reponse = client.delete(
            f"/users/management/delete/{admin['email']}",
            headers=headers_superadmin,
        )

        assert reponse.status_code == 200, reponse.text
        assert mongo_access.utilisateurs_collection.find_one({"_id": admin["_id"]}) is None
