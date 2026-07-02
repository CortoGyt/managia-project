"""
Unit tests for OrganismeService business logic layer.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from fastApiProject.app.services.organisme_service import OrganismeService, organisme_service
from fastApiProject.app.models.organismes_model import Organisme, OrganismeUpdate


@pytest.mark.services
class TestOrganismeService:
    """Unit tests for OrganismeService."""

    @pytest.fixture
    def service(self):
        """Create a fresh service instance for each test."""
        return OrganismeService()

    @pytest.fixture
    def valid_org_dict(self):
        """Valid organisation data."""
        return {
            "nom": "Test Org",
            "adresse": "123 Test St",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "test@org.com"
        }

    # --- CREATE SERVICE TESTS ---

    @patch('app.services.organisme_service.preferences_service')
    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_create_organisme_calls_crud(self, mock_crud_class, mock_pref_service, service, valid_org_dict):
        """Verify create_organisme calls CRUD layer."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.create_organisme.return_value = {"_id": "123", **valid_org_dict}

        service.crud = mock_crud_instance
        result = service.create_organisme(valid_org_dict)

        assert mock_crud_instance.create_organisme.called
        assert result["_id"] == "123"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_create_organisme_returns_created_org(self, mock_crud_class, service, valid_org_dict):
        """Verify organisme creation returns the created org."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        expected_result = {"_id": "org-123", **valid_org_dict}
        mock_crud_instance.create_organisme.return_value = expected_result

        service.crud = mock_crud_instance
        result = service.create_organisme(valid_org_dict)

        # Service should return the created organisme
        assert result == expected_result
        mock_crud_instance.create_organisme.assert_called_once_with(valid_org_dict)

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_create_organisme_handles_crud_exception(self, mock_crud_class, service, valid_org_dict):
        """Verify service propagates CRUD exceptions."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.create_organisme.side_effect = Exception("DB Error")

        service.crud = mock_crud_instance
        with pytest.raises(Exception):
            service.create_organisme(valid_org_dict)

    # --- GET SERVICE TESTS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_get_organisme_calls_crud(self, mock_crud_class, service):
        """Verify get_organisme calls CRUD layer."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.get_organisme.return_value = {"_id": "123", "nom": "Test"}

        service.crud = mock_crud_instance
        result = service.get_organisme("123")

        mock_crud_instance.get_organisme.assert_called_with("123")
        assert result["_id"] == "123"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_get_organisme_returns_none_when_not_found(self, mock_crud_class, service):
        """Verify get_organisme returns None when org doesn't exist."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.get_organisme.return_value = None

        service.crud = mock_crud_instance
        result = service.get_organisme("nonexistent")

        assert result is None

    # --- LIST SERVICE TESTS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_list_organismes_calls_crud(self, mock_crud_class, service):
        """Verify list_organismes calls CRUD layer."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.list_organismes.return_value = [
            {"_id": "1", "nom": "Org1"},
            {"_id": "2", "nom": "Org2"}
        ]

        service.crud = mock_crud_instance
        result = service.list_organismes()

        mock_crud_instance.list_organismes.assert_called()
        assert len(result) == 2

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_list_organismes_returns_empty_list(self, mock_crud_class, service):
        """Verify list_organismes returns empty list when no orgs."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.list_organismes.return_value = []

        service.crud = mock_crud_instance
        result = service.list_organismes()

        assert result == []

    # --- UPDATE SERVICE TESTS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_update_organisme_calls_crud(self, mock_crud_class, service):
        """Verify update_organisme calls CRUD layer."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.update_organisme.return_value = {"_id": "123", "nom": "Updated"}

        service.crud = mock_crud_instance
        update_data = OrganismeUpdate(nom="Updated")
        result = service.update_organisme("123", update_data)

        mock_crud_instance.update_organisme.assert_called()
        assert result["nom"] == "Updated"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_update_organisme_filters_none_values(self, mock_crud_class, service):
        """Verify update_organisme filters out None values."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.get_organisme.return_value = {"_id": "123"}

        service.crud = mock_crud_instance
        update_data = OrganismeUpdate(nom=None)  # Only None values
        result = service.update_organisme("123", update_data)

        # Should return existing org without updating
        mock_crud_instance.get_organisme.assert_called()

    # --- DELETE SERVICE TESTS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_delete_organisme_calls_crud(self, mock_crud_class, service):
        """Verify delete_organisme calls CRUD layer."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.delete_organisme.return_value = MagicMock(deleted_count=1)

        service.crud = mock_crud_instance
        result = service.delete_organisme("123")

        mock_crud_instance.delete_organisme.assert_called_with("123")
        assert result.deleted_count == 1

    # --- SEARCH SERVICE TESTS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_search_organismes_calls_crud(self, mock_crud_class, service):
        """Verify search_organismes calls CRUD layer."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.search_organismes.return_value = [{"_id": "1", "nom": "Paris Org"}]

        service.crud = mock_crud_instance
        result = service.search_organismes("Paris")

        mock_crud_instance.search_organismes.assert_called_with("Paris")
        assert len(result) == 1

    # --- ERROR HANDLING TESTS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_service_handles_crud_exception_on_list(self, mock_crud_class, service):
        """Verify service handles CRUD exceptions properly."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.list_organismes.side_effect = Exception("DB Connection Error")

        service.crud = mock_crud_instance
        with pytest.raises(Exception):
            service.list_organismes()

    # --- SINGLETON TEST ---

    def test_organisme_service_singleton_exists(self):
        """Verify singleton instance is created."""
        assert organisme_service is not None
        assert isinstance(organisme_service, OrganismeService)
