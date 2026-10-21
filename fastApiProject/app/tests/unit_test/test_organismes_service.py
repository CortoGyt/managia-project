"""
Tests unitaires pour la couche de logique métier d'OrganismeService.
"""

from unittest.mock import MagicMock, patch

import pytest

from fastApiProject.app.models.organismes_model import OrganismeUpdate
from fastApiProject.app.services.organisme_service import (
    OrganismeService,
    organisme_service,
)


@pytest.mark.services
class TestOrganismeService:
    """Tests unitaires pour OrganismeService."""

    @pytest.fixture
    def service(self):
        """Crée une nouvelle instance du service pour chaque test."""
        return OrganismeService()

    @pytest.fixture
    def valid_org_dict(self):
        """Données d'organisme valides."""
        return {
            "nom": "Test Org",
            "adresse": "123 Test St",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "test@org.com"
        }

    # --- TESTS DU SERVICE DE CRÉATION ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_create_organisme_calls_crud(self, mock_crud_class, service, valid_org_dict):
        """Vérifie que create_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.create_organisme.return_value = {"_id": "123", **valid_org_dict}

        service.crud = mock_crud_instance
        result = service.create_organisme(valid_org_dict)

        assert mock_crud_instance.create_organisme.called
        assert result["_id"] == "123"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_create_organisme_returns_created_org(self, mock_crud_class, service, valid_org_dict):
        """Vérifie que la création de l'organisme renvoie l'organisme créé."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        expected_result = {"_id": "org-123", **valid_org_dict}
        mock_crud_instance.create_organisme.return_value = expected_result

        service.crud = mock_crud_instance
        result = service.create_organisme(valid_org_dict)

        # Le service devrait renvoyer l'organisme créé
        assert result == expected_result
        mock_crud_instance.create_organisme.assert_called_once_with(valid_org_dict)

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_create_organisme_handles_crud_exception(self, mock_crud_class, service, valid_org_dict):
        """Vérifie que le service propage les exceptions du CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.create_organisme.side_effect = RuntimeError("DB Error")

        service.crud = mock_crud_instance
        with pytest.raises(RuntimeError):
            service.create_organisme(valid_org_dict)

    # --- TESTS DU SERVICE DE LECTURE ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_get_organisme_calls_crud(self, mock_crud_class, service):
        """Vérifie que get_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.get_organisme.return_value = {"_id": "123", "nom": "Test"}

        service.crud = mock_crud_instance
        result = service.get_organisme("123")

        mock_crud_instance.get_organisme.assert_called_with("123")
        assert result["_id"] == "123"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_get_organisme_returns_none_when_not_found(self, mock_crud_class, service):
        """Vérifie que get_organisme renvoie None quand l'organisme n'existe pas."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.get_organisme.return_value = None

        service.crud = mock_crud_instance
        result = service.get_organisme("nonexistent")

        assert result is None

    # --- TESTS DU SERVICE DE LISTE ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_list_organismes_calls_crud(self, mock_crud_class, service):
        """Vérifie que list_organismes appelle la couche CRUD."""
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
        """Vérifie que list_organismes renvoie une liste vide en l'absence d'organismes."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.list_organismes.return_value = []

        service.crud = mock_crud_instance
        result = service.list_organismes()

        assert result == []

    # --- TESTS DU SERVICE DE MISE À JOUR ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_update_organisme_calls_crud(self, mock_crud_class, service):
        """Vérifie que update_organisme appelle la couche CRUD."""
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
        """Vérifie que update_organisme filtre les valeurs None."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.get_organisme.return_value = {"_id": "123"}

        service.crud = mock_crud_instance
        update_data = OrganismeUpdate(nom=None)  # Uniquement des valeurs None
        service.update_organisme("123", update_data)

        # Devrait renvoyer l'organisme existant sans le mettre à jour
        mock_crud_instance.get_organisme.assert_called()

    # --- TESTS DU SERVICE DE SUPPRESSION ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_delete_organisme_calls_crud(self, mock_crud_class, service):
        """Vérifie que delete_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.delete_organisme.return_value = MagicMock(deleted_count=1)

        mock_crud_instance.compter_dependances.return_value = {"utilisateurs": 0, "groupes": 0, "sessions": 0}
        service.crud = mock_crud_instance
        service.facture_crud = MagicMock()
        service.facture_crud.compter_par_organisme.return_value = {"brouillons": 0, "emises": 0}
        result = service.delete_organisme("123")

        mock_crud_instance.delete_organisme.assert_called_with("123")
        assert result.deleted_count == 1

    # --- TESTS DU SERVICE DE RECHERCHE ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_search_organismes_calls_crud(self, mock_crud_class, service):
        """Vérifie que search_organismes appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.search_organismes.return_value = [{"_id": "1", "nom": "Paris Org"}]

        service.crud = mock_crud_instance
        result = service.search_organismes("Paris")

        mock_crud_instance.search_organismes.assert_called_with("Paris")
        assert len(result) == 1

    # --- TESTS DE GESTION DES ERREURS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_service_handles_crud_exception_on_list(self, mock_crud_class, service):
        """Vérifie que le service gère correctement les exceptions du CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.list_organismes.side_effect = RuntimeError("DB Connection Error")

        service.crud = mock_crud_instance
        with pytest.raises(RuntimeError):
            service.list_organismes()

    # --- TEST DU SINGLETON ---

    def test_organisme_service_singleton_exists(self):
        """Vérifie que l'instance singleton est bien créée."""
        assert organisme_service is not None
        assert isinstance(organisme_service, OrganismeService)
