"""
Tests pour ModelsConfigService.

Couverture :
- get_all_models()
- toggle_model()
"""

from unittest.mock import MagicMock, patch

import pytest
from app.core.exceptions import AppException, ValidationException
from app.services.models_config_service import ModelsConfigService


@pytest.fixture
def service():
    """Crée une instance du service."""
    return ModelsConfigService()


@pytest.fixture
def mock_models():
    """Modèles simulés issus de la base de données."""
    return [
        {
            "_id": "id1",
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Fast text model",
            "type": "text",
            "provider": "openai",
            "is_active": True,
            "endpoint": "https://api.openai.com",
        },
        {
            "_id": "id2",
            "model_id": "dall-e-3",
            "display_name": "DALL-E 3",
            "description": "Image generation",
            "type": "image",
            "provider": "openai",
            "is_active": False,
            "endpoint": "https://api.openai.com",
        },
    ]


class TestLectureDeTousLesModeles:
    """Tests de get_all_models()."""

    @patch("app.services.models_config_service.ModelCRUD")
    def test_lecture_reussie_de_tous_les_modeles(self, mock_crud_class, service, mock_models):
        """Test de récupération réussie de tous les modèles."""
        mock_crud = MagicMock()
        mock_crud.list_all_models.return_value = mock_models
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.get_all_models()

        assert len(result) == 2
        assert result[0]["model_id"] == "gpt-4o-mini"
        assert result[1]["model_id"] == "dall-e-3"
        assert result[0]["is_active"] is True
        assert result[1]["is_active"] is False

    @patch("app.services.models_config_service.ModelCRUD")
    def test_lecture_quand_aucun_modele_n_existe(self, mock_crud_class, service):
        """Test de récupération quand aucun modèle n'existe."""
        mock_crud = MagicMock()
        mock_crud.list_all_models.return_value = []
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.get_all_models()

        assert result == []

    @patch("app.services.models_config_service.ModelCRUD")
    def test_erreur_du_crud_a_la_lecture_geree(self, mock_crud_class, service):
        """Test de la gestion d'erreur quand le CRUD échoue."""
        mock_crud = MagicMock()
        mock_crud.list_all_models.side_effect = Exception("DB connection error")
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.get_all_models()

        assert "Échec de la récupération des modèles" in exc_info.value.message


class TestActivationDUnModele:
    """Tests de toggle_model()."""

    @patch("app.services.models_config_service.ModelCRUD")
    def test_activation_ou_desactivation_reussie(self, mock_crud_class, service):
        """Test d'activation/désactivation réussie d'un modèle."""
        mock_model = {"_id": "id1", "model_id": "gpt-4o-mini", "is_active": True}
        updated_model = {**mock_model, "is_active": False}

        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = mock_model
        mock_crud.update_model_active_state.return_value = True
        mock_crud.get_model_by_id.side_effect = [mock_model, updated_model]
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.toggle_model("gpt-4o-mini", False)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["is_active"] is False
        mock_crud.update_model_active_state.assert_called_once()

    @patch("app.services.models_config_service.ModelCRUD")
    def test_activation_d_un_modele_inexistant(self, mock_crud_class, service):
        """Test d'activation/désactivation d'un modèle inexistant."""
        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = None
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(ValidationException) as exc_info:
            service.toggle_model("invalid-id", True)

        assert "introuvable" in exc_info.value.message

    @patch("app.services.models_config_service.ModelCRUD")
    def test_echec_de_la_mise_a_jour_en_base(self, mock_crud_class, service):
        """Test lorsque la mise à jour en base échoue."""
        mock_model = {"model_id": "gpt-4o-mini", "_id": "id1"}

        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = mock_model
        mock_crud.update_model_active_state.return_value = False
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.toggle_model("gpt-4o-mini", False)

        assert "échec" in exc_info.value.message.lower()


class TestMiseEnFormeDUnModele:
    """Tests de _format_model()."""

    def test_mise_en_forme_avec_tous_les_champs(self, service):
        """Test de mise en forme avec tous les champs."""
        raw_model = {
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Fast model",
            "type": "text",
            "provider": "openai",
            "is_active": True,
            "endpoint": "https://api.openai.com",
        }

        result = service._format_model(raw_model)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["display_name"] == "GPT-4o Mini"
        assert result["is_active"] is True

    def test_mise_en_forme_sans_les_champs_optionnels(self, service):
        """Test de mise en forme avec des champs optionnels manquants."""
        raw_model = {
            "model_id": "gpt-4o-mini",
            "type": "text",
            "is_active": True,
        }

        result = service._format_model(raw_model)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["display_name"] == "gpt-4o-mini"
        assert result["description"] == ""
        assert result["provider"] == ""
