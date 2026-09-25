"""Integration tests for organisme admin assignment service methods."""

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.crud.users_crud import UserCRUD
from fastApiProject.app.models.admin_assignment_model import AdminAssignmentCreate
from fastApiProject.app.models.users_model import UserCreate
from fastApiProject.app.services.organisme_service import organisme_service


@pytest.mark.integration
class TestOrganismeAdminService:
    """Test organisme service admin linking methods against test DB."""

    @pytest.fixture
    def setup_data(self, doc_tracker):
        """Setup test data: organisations and admin users."""
        users_crud = UserCRUD()

        admin_user = UserCreate(
            email="test.admin.for.org@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_admin = users_crud.create_user(admin_user)
        admin_id = str(created_admin["_id"])
        doc_tracker.track("users", admin_id)

        org_data = {
            "nom": "Test Admin Org",
            "adresse": "123 Main St",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "admin@testorg.com",
            "org_code": "TESTORG",
        }
        created_org = organisme_service.create_organisme(org_data)
        org_id = created_org["_id"]
        doc_tracker.track("organismes", org_id)

        return {
            "admin_id": admin_id,
            "org_id": org_id,
            "admin_email": "test.admin.for.org@test.com",
        }

    def test_link_existing_admin(self, setup_data, doc_tracker):
        """Test linking existing admin to organisation."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        result = organisme_service._link_existing_admin(org_id, admin_id)

        assert result["admin_ids"] == [admin_id]
        assert result["primary_admin_id"] == admin_id

    def test_link_existing_admin_nonexistent_user(self, setup_data):
        """Test linking non-existent user fails."""
        org_id = setup_data["org_id"]
        fake_admin_id = str(ObjectId())

        with pytest.raises(ValueError, match="Administrateur introuvable"):
            organisme_service._link_existing_admin(org_id, fake_admin_id)

    def test_link_existing_admin_non_admin_user(self, setup_data, doc_tracker):
        """Test linking user without Admin role fails."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]

        user = UserCreate(
            email="test.forme.user@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Formé"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="User",
        )
        created_user = users_crud.create_user(user)
        non_admin_id = str(created_user["_id"])
        doc_tracker.track("users", non_admin_id)

        with pytest.raises(ValueError, match="n'a pas le rôle Admin ou SuperAdmin"):
            organisme_service._link_existing_admin(org_id, non_admin_id)

    def test_create_and_link_new_admin(self, setup_data, doc_tracker):
        """Test creating new admin and linking to organisation."""
        org_id = setup_data["org_id"]

        admin_data = AdminAssignmentCreate(
            mode="create_new",
            email="brandnew.admin@test.com",
            password="BrandNewPass123!",  # pragma: allowlist secret
            prenom="Marc",
            nom="Leblanc",
        )

        result = organisme_service._create_and_link_new_admin(org_id, admin_data)

        assert len(result["admin_ids"]) == 1
        assert result["primary_admin_id"] in result["admin_ids"]

        new_admin_id = result["admin_ids"][0]
        doc_tracker.track("users", new_admin_id)

    def test_multiple_admins_per_org(self, setup_data, doc_tracker):
        """Test linking multiple admins to same organisation."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.create_user(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.track("users", second_admin_id)

        organisme_service._link_existing_admin(org_id, first_admin_id)
        result = organisme_service._link_existing_admin(org_id, second_admin_id)

        assert len(result["admin_ids"]) == 2
        assert first_admin_id in result["admin_ids"]
        assert second_admin_id in result["admin_ids"]
        assert result["primary_admin_id"] == first_admin_id

    def test_prevent_duplicate_admin_link(self, setup_data):
        """Test that linking same admin twice doesn't create duplicate."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        organisme_service._link_existing_admin(org_id, admin_id)
        result = organisme_service._link_existing_admin(org_id, admin_id)

        assert result["admin_ids"].count(admin_id) == 1

    def test_remove_admin_from_org(self, setup_data, doc_tracker):
        """Test removing admin from organisation."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin2@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.create_user(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.track("users", second_admin_id)

        organisme_service._link_existing_admin(org_id, first_admin_id)
        organisme_service._link_existing_admin(org_id, second_admin_id)

        result = organisme_service.remove_admin_from_org(org_id, first_admin_id)

        assert first_admin_id not in result["admin_ids"]
        assert second_admin_id in result["admin_ids"]
        assert result["primary_admin_id"] == second_admin_id

    def test_prevent_remove_last_admin(self, setup_data):
        """Test that removing last admin is blocked."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        organisme_service._link_existing_admin(org_id, admin_id)

        with pytest.raises(ValueError, match="Impossible de retirer le dernier administrateur"):
            organisme_service.remove_admin_from_org(org_id, admin_id)

    def test_transfer_primary_admin(self, setup_data, doc_tracker):
        """Test transferring primary admin role."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin3@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.create_user(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.track("users", second_admin_id)

        organisme_service._link_existing_admin(org_id, first_admin_id)
        organisme_service._link_existing_admin(org_id, second_admin_id)

        result = organisme_service.transfer_primary_admin(org_id, second_admin_id)

        assert result["primary_admin_id"] == second_admin_id

    def test_transfer_primary_to_non_linked_admin(self, setup_data, doc_tracker):
        """Test transferring primary to non-linked admin fails."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        organisme_service._link_existing_admin(org_id, admin_id)

        fake_admin_id = str(ObjectId())
        with pytest.raises(ValueError, match="n'est pas lié à l'organisme"):
            organisme_service.transfer_primary_admin(org_id, fake_admin_id)

    def test_get_org_admins(self, setup_data, doc_tracker):
        """Test retrieving all admins for an organisation."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin4@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.create_user(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.track("users", second_admin_id)

        organisme_service._link_existing_admin(org_id, first_admin_id)
        organisme_service._link_existing_admin(org_id, second_admin_id)

        admins = organisme_service.get_org_admins(org_id)

        assert len(admins) == 2
        primary_admins = [admin for admin in admins if admin.get("is_primary")]
        assert len(primary_admins) == 1
        assert primary_admins[0]["_id"] == first_admin_id

    def test_list_eligible_admins(self, setup_data, doc_tracker):
        """Test listing users eligible to be admins."""
        users_crud = UserCRUD()

        admin_user = UserCreate(
            email="eligible.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_admin = users_crud.create_user(admin_user)
        doc_tracker.track("users", str(created_admin["_id"]))

        forme_user = UserCreate(
            email="ineligible.forme@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Formé"],
            hashed_password=hash_password("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="User",
        )
        created_forme = users_crud.create_user(forme_user)
        doc_tracker.track("users", str(created_forme["_id"]))

        eligible = organisme_service.list_eligible_admins()

        assert len(eligible) >= 1
        eligible_emails = [admin["email"] for admin in eligible]
        assert "eligible.admin@test.com" in eligible_emails
        assert "ineligible.forme@test.com" not in eligible_emails
