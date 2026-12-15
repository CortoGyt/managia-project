"""
Tests d'intégration du service d'assignation d'administrateurs aux organismes : les cas que les routes
(test_organismes_admins.py) ne couvrent pas.
"""

import pytest
from app.models.admin_assignment_model import AdminAssignmentCreate
from app.services.organisme_service import organisme_service
from bson import ObjectId


@pytest.mark.integration
class TestServiceDAssignationDAdmin:

    @pytest.fixture
    def org_id(self, suivi_documents):
        """Organisme sans administrateur, créé par le service."""
        organisme = organisme_service.creer_organisme({
            "nom": "Test Admin Org",
            "adresse": "123 Main St",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "admin@testorg.com",
            "org_code": "TESTORG",
        })
        suivi_documents.suivre_document("organismes", organisme["_id"])
        return organisme["_id"]

    def test_lier_un_utilisateur_inexistant_echoue(self, org_id):
        with pytest.raises(ValueError, match="Administrateur introuvable"):
            organisme_service._lier_admin_existant(org_id, str(ObjectId()))

    def test_creer_un_nouvel_admin_et_le_lier_a_l_organisme(self, org_id, mongo_access, suivi_documents):
        """Mode create_new : le compte est créé avec le rôle Admin puis lié comme administrateur principal."""
        admin_data = AdminAssignmentCreate(
            mode="create_new",
            email="brandnew.admin@test.com",
            password="BrandNewPass123!",  # pragma: allowlist secret
            prenom="Marc",
            nom="Leblanc",
        )

        result = organisme_service._creer_et_lier_nouvel_admin(org_id, admin_data)

        nouvel_admin_id = result["admin_ids"][0]
        suivi_documents.suivre_document("utilisateurs", nouvel_admin_id)
        assert result["admin_ids"] == [nouvel_admin_id]
        assert result["primary_admin_id"] == nouvel_admin_id
        compte = mongo_access.utilisateurs_collection.find_one({"_id": ObjectId(nouvel_admin_id)})
        assert compte["email"] == "brandnew.admin@test.com"
        assert compte["roles"] == ["Admin"]

    def test_lier_deux_fois_le_meme_admin_ne_cree_pas_de_doublon(self, org_id, fabrique_utilisateur_en_base):
        admin_id = str(fabrique_utilisateur_en_base(roles=["Admin"])["_id"])

        organisme_service._lier_admin_existant(org_id, admin_id)
        result = organisme_service._lier_admin_existant(org_id, admin_id)

        assert result["admin_ids"] == [admin_id]

    def test_lister_les_utilisateurs_eligibles_au_role_d_admin(self, fabrique_utilisateur_en_base):
        admin = fabrique_utilisateur_en_base(roles=["Admin"])
        forme = fabrique_utilisateur_en_base(roles=["Formé"])

        eligibles = []
        for compte in organisme_service.lister_admins_eligibles():
            eligibles.append(compte["email"])

        assert admin["email"] in eligibles
        assert forme["email"] not in eligibles

    def test_lier_un_superadmin_ne_lui_donne_pas_d_organisme(self, org_id, mongo_access, fabrique_utilisateur_en_base):
        """Le SuperAdmin peut figurer dans la liste des admins mais reste sans organisme sur son compte."""
        superadmin_id = str(fabrique_utilisateur_en_base(roles=["SuperAdmin"])["_id"])

        result = organisme_service._lier_admin_existant(org_id, superadmin_id)

        assert superadmin_id in result["admin_ids"]
        compte = mongo_access.utilisateurs_collection.find_one({"_id": ObjectId(superadmin_id)})
        assert compte.get("organism_id") is None
