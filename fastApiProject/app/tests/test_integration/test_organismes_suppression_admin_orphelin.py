"""
Tests d'intégration : suppression d'un administrateur dont l'organisme n'existe plus.

Avant le correctif, supprimer l'organisme laissait son administrateur en base avec un organism_id
orphelin, et la suppression de cet utilisateur échouait toujours avec un 409 « Organisme introuvable »
(la synchronisation de admin_ids avant suppression ne trouvait plus l'organisme).
La protection du dernier administrateur d'un organisme existant doit en revanche rester active.
"""


class TestSuppressionDUnAdminOrphelin:
    def test_le_superadmin_supprime_un_admin_dont_l_organisme_a_disparu(
        self, client, mongo_access, fabrique_utilisateur_en_base, db_organisme_factory, headers_superadmin
    ):
        org = db_organisme_factory(org_code="ORPHAN1")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        mongo_access.organismes_collection.update_one(
            {"_id": org["_id"]}, {"$set": {"admin_ids": [str(admin["_id"])]}}
        )

        # L'organisme est supprimé : l'admin devient orphelin
        mongo_access.organismes_collection.delete_one({"_id": org["_id"]})

        response = client.delete(
            f"/users/management/delete/{admin['email']}",
            headers=headers_superadmin,
        )

        assert response.status_code == 200, response.text
        assert mongo_access.utilisateurs_collection.find_one({"_id": admin["_id"]}) is None

    def test_le_dernier_admin_d_un_organisme_existant_reste_protege(
        self, client, mongo_access, fabrique_utilisateur_en_base, db_organisme_factory, headers_superadmin
    ):
        org = db_organisme_factory(org_code="ORPHAN2")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        mongo_access.organismes_collection.update_one(
            {"_id": org["_id"]}, {"$set": {"admin_ids": [str(admin["_id"])]}}
        )

        response = client.delete(
            f"/users/management/delete/{admin['email']}",
            headers=headers_superadmin,
        )

        assert response.status_code == 409, response.text
        assert mongo_access.utilisateurs_collection.find_one({"_id": admin["_id"]}) is not None
