"""
Tests unitaires pour la couche de logique métier d'OrganismeService.
"""

from unittest.mock import MagicMock, patch

import pytest
from app.models.organismes_model import OrganismeUpdate
from app.services.organisme_service import (
    OrganismeService,
    organisme_service,
)


@pytest.mark.services
class TestServiceDesOrganismes:
    """Tests unitaires pour OrganismeService."""

    @pytest.fixture
    def service(self):
        """Crée une nouvelle instance du service pour chaque test."""
        return OrganismeService()

    @pytest.fixture
    def dict_organisme_valide(self):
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
    def test_la_creation_appelle_la_couche_crud(self, mock_crud_class, service, dict_organisme_valide):
        """Vérifie que creer_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.creer_organisme.return_value = {"_id": "123", **dict_organisme_valide}

        service.crud = mock_crud_instance
        result = service.creer_organisme(dict_organisme_valide)

        assert mock_crud_instance.creer_organisme.called
        assert result["_id"] == "123"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_creation_renvoie_l_organisme_cree(self, mock_crud_class, service, dict_organisme_valide):
        """Vérifie que la création de l'organisme renvoie l'organisme créé."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        expected_result = {"_id": "org-123", **dict_organisme_valide}
        mock_crud_instance.creer_organisme.return_value = expected_result

        service.crud = mock_crud_instance
        result = service.creer_organisme(dict_organisme_valide)

        # Le service devrait renvoyer l'organisme créé
        assert result == expected_result
        mock_crud_instance.creer_organisme.assert_called_once_with(dict_organisme_valide)

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_creation_propage_les_exceptions_du_crud(self, mock_crud_class, service, dict_organisme_valide):
        """Vérifie que le service propage les exceptions du CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.creer_organisme.side_effect = RuntimeError("DB Error")

        service.crud = mock_crud_instance
        with pytest.raises(RuntimeError):
            service.creer_organisme(dict_organisme_valide)

    # --- TESTS DU SERVICE DE LECTURE ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_lecture_appelle_la_couche_crud(self, mock_crud_class, service):
        """Vérifie que obtenir_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.obtenir_organisme.return_value = {"_id": "123", "nom": "Test"}

        service.crud = mock_crud_instance
        result = service.obtenir_organisme("123")

        mock_crud_instance.obtenir_organisme.assert_called_with("123")
        assert result["_id"] == "123"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_lecture_d_un_organisme_inexistant_renvoie_none(self, mock_crud_class, service):
        """Vérifie que obtenir_organisme renvoie None quand l'organisme n'existe pas."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.obtenir_organisme.return_value = None

        service.crud = mock_crud_instance
        result = service.obtenir_organisme("nonexistent")

        assert result is None

    # --- TESTS DU SERVICE DE LISTE ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_liste_appelle_la_couche_crud(self, mock_crud_class, service):
        """Vérifie que lister_organismes appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.lister_organismes.return_value = [
            {"_id": "1", "nom": "Org1"},
            {"_id": "2", "nom": "Org2"}
        ]

        service.crud = mock_crud_instance
        result = service.lister_organismes()

        mock_crud_instance.lister_organismes.assert_called()
        assert len(result) == 2

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_le_service_renvoie_une_liste_vide_sans_organisme(self, mock_crud_class, service):
        """Vérifie que lister_organismes renvoie une liste vide en l'absence d'organismes."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.lister_organismes.return_value = []

        service.crud = mock_crud_instance
        result = service.lister_organismes()

        assert result == []

    # --- TESTS DU SERVICE DE MISE À JOUR ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_modification_appelle_la_couche_crud(self, mock_crud_class, service):
        """Vérifie que mettre_a_jour_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.mettre_a_jour_organisme.return_value = {"_id": "123", "nom": "Updated"}

        service.crud = mock_crud_instance
        update_data = OrganismeUpdate(nom="Updated")
        result = service.mettre_a_jour_organisme("123", update_data)

        mock_crud_instance.mettre_a_jour_organisme.assert_called()
        assert result["nom"] == "Updated"

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_modification_ignore_les_valeurs_none(self, mock_crud_class, service):
        """Vérifie que mettre_a_jour_organisme filtre les valeurs None."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.obtenir_organisme.return_value = {"_id": "123"}

        service.crud = mock_crud_instance
        update_data = OrganismeUpdate(nom=None)  # Uniquement des valeurs None
        service.mettre_a_jour_organisme("123", update_data)

        # Devrait renvoyer l'organisme existant sans le mettre à jour
        mock_crud_instance.obtenir_organisme.assert_called()

    # --- TESTS DU SERVICE DE SUPPRESSION ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_suppression_appelle_la_couche_crud(self, mock_crud_class, service):
        """Vérifie que supprimer_organisme appelle la couche CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.supprimer_organisme.return_value = MagicMock(deleted_count=1)

        mock_crud_instance.compter_dependances.return_value = {"utilisateurs": 0, "groupes": 0, "sessions": 0}
        service.crud = mock_crud_instance
        service.facture_crud = MagicMock()
        service.facture_crud.compter_par_organisme.return_value = {"brouillons": 0, "emises": 0}
        result = service.supprimer_organisme("123")

        mock_crud_instance.supprimer_organisme.assert_called_with("123")
        assert result.deleted_count == 1

    # --- TESTS DE GESTION DES ERREURS ---

    @patch('app.services.organisme_service.OrganismeCRUD')
    def test_la_liste_propage_les_exceptions_du_crud(self, mock_crud_class, service):
        """Vérifie que le service gère correctement les exceptions du CRUD."""
        mock_crud_instance = MagicMock()
        mock_crud_class.return_value = mock_crud_instance
        mock_crud_instance.lister_organismes.side_effect = RuntimeError("DB Connection Error")

        service.crud = mock_crud_instance
        with pytest.raises(RuntimeError):
            service.lister_organismes()

    # --- TEST DU SINGLETON ---

    def test_l_instance_unique_du_service_existe(self):
        """Vérifie que l'instance singleton est bien créée."""
        assert organisme_service is not None
        assert isinstance(organisme_service, OrganismeService)
