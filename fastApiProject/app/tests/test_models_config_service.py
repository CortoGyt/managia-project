"""
Tests for ModelsConfigService.

Coverage:
- get_all_models()
- toggle_model()
- _update_json_config()
- _trigger_sync()
"""

import pytest
import json
import os
import tempfile
from unittest.mock import patch, MagicMock, mock_open
from app.services.models_config_service import ModelsConfigService
from app.core.exceptions import AppException, ValidationException


@pytest.fixture
def service():
    """Create service instance"""
    return ModelsConfigService()


@pytest.fixture
def mock_models():
    """Mock models from database"""
    return [
        {
            "_id": "id1",
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Fast text model",
            "type": "text",
            "provider": "openai",
            "is_active": True,
            "endpoint": "https://api.openai.com"
        },
        {
            "_id": "id2",
            "model_id": "dall-e-3",
            "display_name": "DALL-E 3",
            "description": "Image generation",
            "type": "image",
            "provider": "openai",
            "is_active": False,
            "endpoint": "https://api.openai.com"
        }
    ]


class TestGetAllModels:
    """Tests for get_all_models()"""

    @patch('app.services.models_config_service.ModelCRUD')
    def test_get_all_models_success(self, mock_crud_class, service, mock_models):
        """Test successful retrieval of all models"""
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

    @patch('app.services.models_config_service.ModelCRUD')
    def test_get_all_models_empty(self, mock_crud_class, service):
        """Test retrieval when no models exist"""
        mock_crud = MagicMock()
        mock_crud.list_all_models.return_value = []
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.get_all_models()

        assert result == []

    @patch('app.services.models_config_service.ModelCRUD')
    def test_get_all_models_error(self, mock_crud_class, service):
        """Test error handling when CRUD fails"""
        mock_crud = MagicMock()
        mock_crud.list_all_models.side_effect = Exception("DB connection error")
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.get_all_models()

        assert "Failed to fetch models" in exc_info.value.message


class TestToggleModel:
    """Tests for toggle_model()"""

    @patch('app.services.models_config_service.ModelCRUD')
    @patch.object(ModelsConfigService, '_update_json_config')
    @patch.object(ModelsConfigService, '_trigger_sync')
    def test_toggle_model_success(self, mock_sync, mock_update_json, mock_crud_class, service):
        """Test successful model toggle"""
        mock_model = {
            "_id": "id1",
            "model_id": "gpt-4o-mini",
            "is_active": True
        }
        updated_model = {**mock_model, "is_active": False}

        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = mock_model
        mock_crud.update_model_active_state.return_value = True
        mock_crud.get_model_by_id.side_effect = [mock_model, updated_model]  # First call checks exist, second returns updated
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.toggle_model("gpt-4o-mini", False)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["is_active"] is False
        mock_update_json.assert_called_once_with("gpt-4o-mini", False)
        mock_sync.assert_called_once()

    @patch('app.services.models_config_service.ModelCRUD')
    def test_toggle_model_not_found(self, mock_crud_class, service):
        """Test toggling non-existent model"""
        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = None
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(ValidationException) as exc_info:
            service.toggle_model("invalid-id", True)

        assert "not found" in exc_info.value.message

    @patch('app.services.models_config_service.ModelCRUD')
    def test_toggle_model_db_update_fails(self, mock_crud_class, service):
        """Test when database update fails"""
        mock_model = {"model_id": "gpt-4o-mini", "_id": "id1"}

        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = mock_model
        mock_crud.update_model_active_state.return_value = False  # Update failed
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.toggle_model("gpt-4o-mini", False)

        assert "failed" in exc_info.value.message.lower()

    @patch('app.services.models_config_service.ModelCRUD')
    @patch.object(ModelsConfigService, '_update_json_config')
    @patch.object(ModelsConfigService, '_trigger_sync')
    def test_toggle_model_json_update_fails(self, mock_sync, mock_update_json, mock_crud_class, service):
        """Test when JSON update fails"""
        mock_model = {"model_id": "gpt-4o-mini", "_id": "id1"}

        mock_crud = MagicMock()
        mock_crud.get_model_by_id.return_value = mock_model
        mock_crud.update_model_active_state.return_value = True
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        mock_update_json.side_effect = AppException(
            message="JSON update failed",
            log_details="File write error"
        )

        with pytest.raises(AppException) as exc_info:
            service.toggle_model("gpt-4o-mini", False)

        assert "configuration file" in exc_info.value.message.lower()


class TestUpdateJsonConfig:
    """Tests for _update_json_config()"""

    def test_update_json_config_success(self, service):
        """Test successful JSON update"""
        # Create temp JSON file
        config_data = [
            {"model_id": "gpt-4o-mini", "is_active": True},
            {"model_id": "dall-e-3", "is_active": True}
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            temp_path = f.name

        try:
            # Patch the JSON_PATH
            with patch('app.services.models_config_service.JSON_PATH', temp_path):
                service._update_json_config("gpt-4o-mini", False)

            # Verify update
            with open(temp_path, 'r') as f:
                updated = json.load(f)

            assert updated[0]["is_active"] is False
            assert updated[1]["is_active"] is True

        finally:
            os.unlink(temp_path)

    def test_update_json_config_not_found(self, service):
        """Test when JSON path doesn't exist"""
        with patch('app.services.models_config_service.JSON_PATH', '/nonexistent/path.json'):
            with pytest.raises(AppException) as exc_info:
                service._update_json_config("gpt-4o-mini", False)

            assert "Configuration file not found" in exc_info.value.message

    def test_update_json_config_model_not_in_file(self, service):
        """Test when model_id not in JSON"""
        config_data = [{"model_id": "other-model", "is_active": True}]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            temp_path = f.name

        try:
            with patch('app.services.models_config_service.JSON_PATH', temp_path):
                with pytest.raises(ValidationException) as exc_info:
                    service._update_json_config("gpt-4o-mini", False)

                assert "not found in config file" in exc_info.value.message

        finally:
            os.unlink(temp_path)

    def test_update_json_config_invalid_json(self, service):
        """Test handling of corrupted JSON"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json")
            temp_path = f.name

        try:
            with patch('app.services.models_config_service.JSON_PATH', temp_path):
                with pytest.raises(AppException) as exc_info:
                    service._update_json_config("gpt-4o-mini", False)

                assert "Invalid configuration file format" in exc_info.value.message

        finally:
            os.unlink(temp_path)


class TestTriggerSync:
    """Tests for _trigger_sync()"""

    @patch('app.services.models_config_service.subprocess.run')
    def test_trigger_sync_success(self, mock_run, service):
        """Test successful sync execution"""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "Processed 5 entries, changes planned: 1"
        mock_result.stderr = ""
        mock_run.return_value = mock_result

        # Should not raise
        service._trigger_sync()

        mock_run.assert_called_once()

    @patch('app.services.models_config_service.SYNC_SCRIPT', '/nonexistent/script.py')
    def test_trigger_sync_script_not_found(self, service):
        """Test when sync script doesn't exist"""
        with pytest.raises(AppException) as exc_info:
            service._trigger_sync()

        assert "Sync script not found" in exc_info.value.message

    @patch('app.services.models_config_service.subprocess.run')
    def test_trigger_sync_script_fails(self, mock_run, service):
        """Test when sync script fails"""
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = ""
        mock_result.stderr = "Database connection failed"
        mock_run.return_value = mock_result

        with pytest.raises(AppException) as exc_info:
            service._trigger_sync()

        assert "sync" in exc_info.value.message.lower() or "failed" in exc_info.value.message.lower()

    @patch('app.services.models_config_service.subprocess.run')
    def test_trigger_sync_timeout(self, mock_run, service):
        """Test when sync process times out"""
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired('cmd', 30)

        with pytest.raises(AppException) as exc_info:
            service._trigger_sync()

        assert "timed out" in exc_info.value.message.lower()


class TestFormatModel:
    """Tests for _format_model()"""

    def test_format_model_complete(self, service):
        """Test formatting with all fields"""
        raw_model = {
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Fast model",
            "type": "text",
            "provider": "openai",
            "is_active": True,
            "endpoint": "https://api.openai.com"
        }

        result = service._format_model(raw_model)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["display_name"] == "GPT-4o Mini"
        assert result["is_active"] is True

    def test_format_model_missing_fields(self, service):
        """Test formatting with missing optional fields"""
        raw_model = {
            "model_id": "gpt-4o-mini",
            "type": "text",
            "is_active": True
        }

        result = service._format_model(raw_model)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["display_name"] == "gpt-4o-mini"  # Falls back to model_id
        assert result["description"] == ""
        assert result["provider"] == ""
