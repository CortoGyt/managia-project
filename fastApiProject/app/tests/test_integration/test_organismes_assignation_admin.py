"""Tests d'intégration pour l'assignation d'administrateur lors de la création d'un organisme."""

import pytest
from app.core.security import hacher_mot_de_passe
from app.crud.users_crud import UserCRUD
from app.models.admin_assignment_model import AdminAssignmentCreate
from app.models.users_model import UserCreate
from app.services.organisme_service import organisme_service


@pytest.mark.integration
class TestIntegrationDeLAssignationDAdmin:
    """Tests d'intégration des flux de création d'assignation d'administrateur."""

    @pytest.fixture
    def utilisateur_admin(self, suivi_documents):
        """Crée un utilisateur admin pour les tests."""
        users_crud = UserCRUD()
        utilisateur_admin = UserCreate(
            email="integration.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created = users_crud.creer_utilisateur(utilisateur_admin)
        admin_id = str(created["_id"])
        suivi_documents.suivre_document("utilisateurs", admin_id)
        return admin_id

    def test_creer_un_organisme_en_liant_un_admin_existant(self, utilisateur_admin, suivi_documents):
        """Test de création d'un organisme puis de liaison à un admin existant dans un même flux."""
        org_data = {
            "nom": "Org With Linked Admin",
            "adresse": "456 Oak Ave",
            "ville": "Lyon",
            "code_postal": "69000",
            "contact": "contact@orglinked.com",
            "org_code": "TESTORG",
        }

        created_org = organisme_service.creer_organisme(org_data)
        org_id = created_org["_id"]
        suivi_documents.suivre_document("organismes", org_id)

        result = organisme_service._lier_admin_existant(org_id, utilisateur_admin)

        assert result["admin_ids"] == [utilisateur_admin]
        assert result["primary_admin_id"] == utilisateur_admin

    def test_creer_un_organisme_avec_un_nouvel_admin(self, suivi_documents):
        """Test de création d'un organisme avec un nouvel admin créé à la volée."""
        org_data = {
            "nom": "Org With New Admin",
            "adresse": "789 Pine Rd",
            "ville": "Marseille",
            "code_postal": "13000",
            "contact": "contact@orgnew.com",
            "org_code": "TESTORG",
        }

        created_org = organisme_service.creer_organisme(org_data)
        org_id = created_org["_id"]
        suivi_documents.suivre_document("organismes", org_id)

        admin_data = AdminAssignmentCreate(
            mode="create_new",
            email="inline.admin@test.com",
            password="InlinePass123!",  # pragma: allowlist secret
            prenom="Pierre",
            nom="Martin",
        )

        result = organisme_service._creer_et_lier_nouvel_admin(org_id, admin_data)
        new_admin_id = result["admin_ids"][0]
        suivi_documents.suivre_document("utilisateurs", new_admin_id)

        assert len(result["admin_ids"]) == 1
        assert result["primary_admin_id"] == new_admin_id
