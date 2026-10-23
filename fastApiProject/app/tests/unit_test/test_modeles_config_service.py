"""
Tests pour ModelsConfigService.

Couverture :
- get_all_models()
- toggle_model()
- _update_json_config()
- _trigger_sync()
"""

import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from app.core.exceptions import AppException, ValidationException
from app.services.models_config_service import ModelsConfigService
from pymongo.errors import PyMongoError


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


class TestGetAllModels:
    """Tests de get_all_models()."""

    @patch("app.services.models_config_service.ModelCRUD")
    def test_get_all_models_success(self, mock_crud_class, service, mock_models):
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
    def test_get_all_models_empty(self, mock_crud_class, service):
        """Test de récupération quand aucun modèle n'existe."""
        mock_crud = MagicMock()
        mock_crud.list_all_models.return_value = []
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.get_all_models()

        assert result == []

    @patch("app.services.models_config_service.ModelCRUD")
    def test_get_all_models_error(self, mock_crud_class, service):
        """Test de la gestion d'erreur quand le CRUD échoue."""
        mock_crud = MagicMock()
        mock_crud.list_all_models.side_effect = Exception("DB connection error")
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.get_all_models()

        assert "Échec de la récupération des modèles" in exc_info.value.message


class TestToggleModel:
    """Tests de toggle_model()."""

    @patch("app.services.models_config_service.ModelCRUD")
    @patch.object(ModelsConfigService, "_update_json_config")
    @patch.object(ModelsConfigService, "_trigger_sync")
    def test_toggle_model_success(self, mock_sync, mock_update_json, mock_crud_class, service):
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
        mock_update_json.assert_called_once_with("gpt-4o-mini", False)
        mock_sync.assert_called_once()

    @patch("app.services.models_config_service.ModelCRUD")
    def test_toggle_model_not_found(self, mock_crud_class, service):
        """Test d'activation/désactivation d'un modèle inexistant."""
        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = None
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(ValidationException) as exc_info:
            service.toggle_model("invalid-id", True)

        assert "introuvable" in exc_info.value.message

    @patch("app.services.models_config_service.ModelCRUD")
    def test_toggle_model_db_update_fails(self, mock_crud_class, service):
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

    @patch("app.services.models_config_service.ModelCRUD")
    @patch.object(ModelsConfigService, "_update_json_config")
    @patch.object(ModelsConfigService, "_trigger_sync")
    def test_toggle_model_json_update_fails(self, mock_sync, mock_update_json, mock_crud_class, service):
        """Test lorsque la mise à jour du JSON échoue."""
        mock_model = {"model_id": "gpt-4o-mini", "_id": "id1"}

        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = mock_model
        mock_crud.update_model_active_state.return_value = True
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        mock_update_json.side_effect = AppException(
            message="JSON update failed",
            log_details="File write error",
        )

        with pytest.raises(AppException) as exc_info:
            service.toggle_model("gpt-4o-mini", False)

        assert "fichier de configuration" in exc_info.value.message.lower()

    @patch("app.services.models_config_service.ModelCRUD")
    @patch.object(ModelsConfigService, "_update_json_config")
    @patch.object(ModelsConfigService, "_trigger_sync")
    def test_toggle_model_json_fails_restaure_modele_actif(self, mock_sync, mock_update_json, mock_crud_class, service):
        """Si le JSON échoue, un modèle actif qu'on désactivait est remis actif en base."""
        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = {"model_id": "gpt-4o-mini", "is_active": True}
        mock_crud.update_model_active_state.return_value = True
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud
        mock_update_json.side_effect = AppException(message="échec", log_details="écriture impossible")

        with pytest.raises(AppException):
            service.toggle_model("gpt-4o-mini", False)

        assert mock_crud.update_model_active_state.call_count == 2
        assert mock_crud.update_model_active_state.call_args.args == ("gpt-4o-mini", True)
        mock_sync.assert_not_called()

    @patch("app.services.models_config_service.ModelCRUD")
    @patch.object(ModelsConfigService, "_update_json_config")
    @patch.object(ModelsConfigService, "_trigger_sync")
    def test_toggle_model_json_fails_restaure_modele_desactive(self, mock_sync, mock_update_json, mock_crud_class, service):
        """Si le JSON échoue, un modèle désactivé qu'on réactivait retrouve son motif, son auteur et sa date."""
        date = datetime(2026, 10, 1, 8, 30, tzinfo=timezone.utc)
        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = {
            "model_id": "dall-e-3",
            "is_active": False,
            "disabled_reason": "Trop cher",
            "disabled_by": "admin@test.com",
            "disabled_at": date.isoformat(),
        }
        mock_crud.update_model_active_state.return_value = True
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud
        mock_update_json.side_effect = AppException(message="échec", log_details="écriture impossible")

        with pytest.raises(AppException):
            service.toggle_model("dall-e-3", True)

        retour = mock_crud.update_model_active_state.call_args
        assert retour.args == ("dall-e-3", False)
        assert retour.kwargs == {
            "disabled_reason": "Trop cher",
            "disabled_by": "admin@test.com",
            "disabled_at": date,
        }

    @patch("app.services.models_config_service.ModelCRUD")
    @patch.object(ModelsConfigService, "_update_json_config")
    @patch.object(ModelsConfigService, "_trigger_sync")
    def test_toggle_model_json_fails_retour_arriere_impossible(self, mock_sync, mock_update_json, mock_crud_class, service):
        """Si le retour arrière échoue aussi, l'erreur renvoyée reste celle du fichier de configuration."""
        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = {"model_id": "gpt-4o-mini", "is_active": True}
        mock_crud.update_model_active_state.side_effect = [True, PyMongoError("coupure")]
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud
        mock_update_json.side_effect = AppException(message="échec", log_details="écriture impossible")

        with pytest.raises(AppException) as exc_info:
            service.toggle_model("gpt-4o-mini", False)

        assert "fichier de configuration" in exc_info.value.message.lower()


class TestUpdateJsonConfig:
    """Tests de _update_json_config()."""

    def test_update_json_config_success(self, service):
        """Test de mise à jour JSON réussie."""
        config_data = [
            {"model_id": "gpt-4o-mini", "is_active": True},
            {"model_id": "dall-e-3", "is_active": True},
        ]

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as file_handle:
            json.dump(config_data, file_handle)
            temp_path = file_handle.name

        try:
            with patch("app.services.models_config_service.JSON_PATH", temp_path):
                service._update_json_config("gpt-4o-mini", False)

            with open(temp_path, "r", encoding="utf-8") as file_handle:
                updated = json.load(file_handle)

            assert updated[0]["is_active"] is False
            assert updated[1]["is_active"] is True
        finally:
            os.unlink(temp_path)

    def test_update_json_config_not_found(self, service):
        """Test lorsque le chemin JSON n'existe pas."""
        with patch("app.services.models_config_service.JSON_PATH", "/nonexistent/path.json"):
            with pytest.raises(AppException) as exc_info:
                service._update_json_config("gpt-4o-mini", False)

            assert "Fichier de configuration introuvable" in exc_info.value.message

    def test_update_json_config_model_not_in_file(self, service):
        """Test lorsque model_id n'est pas dans le JSON."""
        config_data = [{"model_id": "other-model", "is_active": True}]

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as file_handle:
            json.dump(config_data, file_handle)
            temp_path = file_handle.name

        try:
            with patch("app.services.models_config_service.JSON_PATH", temp_path):
                with pytest.raises(ValidationException) as exc_info:
                    service._update_json_config("gpt-4o-mini", False)

                assert "introuvable dans le fichier de configuration" in exc_info.value.message
        finally:
            os.unlink(temp_path)

    def test_update_json_config_invalid_json(self, service):
        """Test de la gestion d'un JSON corrompu."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as file_handle:
            file_handle.write("{ invalid json")
            temp_path = file_handle.name

        try:
            with patch("app.services.models_config_service.JSON_PATH", temp_path):
                with pytest.raises(AppException) as exc_info:
                    service._update_json_config("gpt-4o-mini", False)

                assert "Format de fichier de configuration invalide" in exc_info.value.message
        finally:
            os.unlink(temp_path)


class TestTriggerSync:
    """Tests de _trigger_sync()."""

    @patch("app.services.models_config_service.subprocess.run")
    def test_trigger_sync_success(self, mock_run, service):
        """Test d'exécution réussie de la synchronisation."""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "Processed 5 entries, changes planned: 1"
        mock_result.stderr = ""
        mock_run.return_value = mock_result

        service._trigger_sync()

        mock_run.assert_called_once()

    @patch("app.services.models_config_service.SYNC_SCRIPT", "/nonexistent/script.py")
    def test_trigger_sync_script_not_found(self, service):
        """Test lorsque le script de synchronisation n'existe pas."""
        with pytest.raises(AppException) as exc_info:
            service._trigger_sync()

        assert "Script de synchronisation introuvable" in exc_info.value.message

    @patch("app.services.models_config_service.subprocess.run")
    def test_trigger_sync_script_fails(self, mock_run, service):
        """Test lorsque le script de synchronisation échoue."""
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = ""
        mock_result.stderr = "Database connection failed"
        mock_run.return_value = mock_result

        with pytest.raises(AppException) as exc_info:
            service._trigger_sync()

        assert "sync" in exc_info.value.message.lower() or "failed" in exc_info.value.message.lower()

    @patch("app.services.models_config_service.subprocess.run")
    def test_trigger_sync_timeout(self, mock_run, service):
        """Test lorsque le processus de synchronisation expire."""
        mock_run.side_effect = subprocess.TimeoutExpired("cmd", 30)

        with pytest.raises(AppException) as exc_info:
            service._trigger_sync()

        assert "a expiré" in exc_info.value.message.lower()


class TestFormatModel:
    """Tests de _format_model()."""

    def test_format_model_complete(self, service):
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

    def test_format_model_missing_fields(self, service):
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
