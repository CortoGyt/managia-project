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
    def admin_user(self, doc_tracker):
        """Crée un utilisateur admin pour les tests."""
        users_crud = UserCRUD()
        admin_user = UserCreate(
            email="integration.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created = users_crud.creer_utilisateur(admin_user)
        admin_id = str(created["_id"])
        doc_tracker.suivre_document("utilisateurs", admin_id)
        return admin_id

    def test_creer_un_organisme_en_liant_un_admin_existant(self, admin_user, doc_tracker):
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
        doc_tracker.suivre_document("organismes", org_id)

        result = organisme_service._lier_admin_existant(org_id, admin_user)

        assert result["admin_ids"] == [admin_user]
        assert result["primary_admin_id"] == admin_user

    def test_creer_un_organisme_avec_un_nouvel_admin(self, doc_tracker):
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
        doc_tracker.suivre_document("organismes", org_id)

        admin_data = AdminAssignmentCreate(
            mode="create_new",
            email="inline.admin@test.com",
            password="InlinePass123!",  # pragma: allowlist secret
            prenom="Pierre",
            nom="Martin",
        )

        result = organisme_service._creer_et_lier_nouvel_admin(org_id, admin_data)
        new_admin_id = result["admin_ids"][0]
        doc_tracker.suivre_document("utilisateurs", new_admin_id)

        assert len(result["admin_ids"]) == 1
        assert result["primary_admin_id"] == new_admin_id
