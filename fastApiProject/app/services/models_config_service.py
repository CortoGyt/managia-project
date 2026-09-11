"""
Models Configuration Service

Handles model enable/disable operations, retrieval of all models,
and sync logic with models_config.json.
"""

import json
import os
import subprocess
from datetime import datetime, timezone

from app.connector.connectorBDD import MongoAccess
from app.core.exceptions import AppException, ValidationException
from app.core.logger import get_logger
from app.crud.model_crud import ModelCRUD
from app.services.base import ServiceBase
from pymongo.errors import PyMongoError

logger = get_logger(__name__)

# Compute paths - use absolute paths to avoid issues with relative path resolution
def _get_json_path():
    """Get absolute path to models_config.json"""
    # Try using __file__ from current module
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        json_path = os.path.join(root, 'connector', 'models_config.json')
        if os.path.exists(json_path):
            return json_path
    except (OSError, FileNotFoundError):
        pass

    # Fallback: try from PYTHONPATH or known locations
    for base_path in ['/fastApiProject', '/app', os.getcwd()]:
        json_path = os.path.join(base_path, 'app', 'connector', 'models_config.json')
        if os.path.exists(json_path):
            return json_path

    # Return best guess
    return os.path.join('/fastApiProject', 'app', 'connector', 'models_config.json')

def _get_sync_script():
    """Get absolute path to sync_models_config.py"""
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        script = os.path.join(root, '..', 'scripts', 'sync_models_config.py')
        if os.path.exists(script):
            return script
    except (OSError, FileNotFoundError):
        pass

    # Fallback
    for base_path in ['/fastApiProject', '/app', os.getcwd()]:
        script = os.path.join(base_path, 'scripts', 'sync_models_config.py')
        if os.path.exists(script):
            return script

    return os.path.join('/fastApiProject', 'scripts', 'sync_models_config.py')

JSON_PATH = _get_json_path()
SYNC_SCRIPT = _get_sync_script()


class ModelsConfigService(ServiceBase):
    """
    Service for managing model configurations.
    Handles toggling model states and syncing with JSON config.
    """

    def __init__(self):
        super().__init__()
        self.crud = ModelCRUD()
        self.mongo_access = MongoAccess()

    def get_all_models(self) -> list[dict]:
        """
        Get all models (active and inactive) with their current state.
        Grouped and formatted for UI.
        """
        try:
            models = self.crud.list_all_models()
            result = []
            for m in models:
                result.append(self._format_model(m))
            return result
        except PyMongoError as e:
            logger.error(f"Error fetching all models: {e!s}")
            raise AppException(
                message="Failed to fetch models",
                log_details=f"Error in get_all_models: {e!s}"
            )
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: catch-all fallback for errors PyMongoError doesn't cover (AttributeError,
            # TypeError, etc.); client message stays generic, full detail kept in log_details
            logger.error(f"Unexpected error fetching all models: {e!s}")
            raise AppException(
                message="Failed to fetch models",
                log_details=f"Unexpected error in get_all_models: {e!s}"
            )

    def toggle_model(
        self,
        model_id: str,
        is_active: bool,
        disabled_reason: str | None = None,
        disabled_by: str | None = None
    ) -> dict:
        """
        Toggle model active/inactive state and trigger sync.

        If disabling (is_active=False), checks that no active/future sessions
        currently allocate this model.

        Args:
            model_id: Model ID to toggle
            is_active: New state (True = active, False = inactive)
            disabled_reason: Required if is_active is False; reason for disabling
            disabled_by: User email performing the action (for audit)

        Returns:
            Updated model dict

        Raises:
            ValidationException: If model_id not found, or if model is in use by active sessions
            AppException: If sync fails
        """
        # Check model exists
        model = self.crud.get_model_by_id(model_id)
        if not model:
            logger.warning(f"Model not found: {model_id}")
            raise ValidationException(
                message=f"Model '{model_id}' not found",
                log_details=f"Attempted to toggle non-existent model: {model_id}"
            )

        # If disabling, check for active sessions using this model
        if not is_active:
            active_sessions = self._find_sessions_using_model(model_id)
            if active_sessions:
                session_ids = []
                for s in active_sessions[:3]:
                    session_ids.append(str(s.get("_id", "?")))
                logger.warning(
                    f"Cannot disable model {model_id}: in use by {len(active_sessions)} session(s). "
                    f"Examples: {', '.join(session_ids)}"
                )
                raise ValidationException(
                    message=f"Cannot disable model '{model_id}': actively allocated to {len(active_sessions)} current/future session(s)",
                    log_details=f"Model {model_id} in use by sessions: {', '.join(session_ids)}"
                )

        # Update in DB
        try:
            success = self.crud.update_model_active_state(
                model_id,
                is_active,
                disabled_reason=disabled_reason if not is_active else None,
                disabled_by=disabled_by if not is_active else None,
                disabled_at=datetime.now(timezone.utc) if not is_active else None
            )
            if not success:
                raise AppException(
                    message="Failed to update model state in database",
                    log_details=f"Database update failed for model: {model_id}"
                )
        except PyMongoError as e:
            logger.error(f"Error updating model state: {e!s}")
            raise AppException(
                message="Failed to update model state",
                log_details=str(e)
            )

        # Update JSON config
        try:
            self._update_json_config(model_id, is_active)
        except AppException as e:
            logger.error(f"Error updating JSON config: {e!s}")
            raise AppException(
                message="Failed to update configuration file",
                log_details=str(e)
            )
        except (FileNotFoundError, OSError) as e:
            logger.error(f"Error updating JSON config: {e!s}")
            raise AppException(
                message="Failed to update configuration file",
                log_details=str(e)
            )

        # Trigger sync script
        try:
            self._trigger_sync()
        except (OSError, FileNotFoundError, subprocess.CalledProcessError) as e:
            logger.error(f"Error triggering sync: {e!s}")
            # Don't fail - sync is secondary to DB update
            logger.warning(f"Sync may have failed for model {model_id}, but DB was updated")

        # Return updated model
        updated_model = self.crud.get_model_by_id(model_id)
        return self._format_model(updated_model)

    def _format_model(self, model: dict) -> dict:
        """Format MongoDB model doc for API response"""
        return {
            "model_id": model.get("model_id"),
            "display_name": model.get("display_name", model.get("model_id")),
            "description": model.get("description", ""),
            "type": model.get("type", "text"),
            "provider": model.get("provider", ""),
            "is_active": model.get("is_active", False),
            "endpoint": model.get("endpoint", ""),
            "disabled_reason": model.get("disabled_reason"),
            "disabled_by": model.get("disabled_by"),
            "disabled_at": model.get("disabled_at"),
        }

    def _find_sessions_using_model(self, model_id: str) -> list[dict]:
        """
        Find all active/future sessions that have allocated this model.

        Queries sessions_collection for:
        - model_allocation contains model_id
        - status = "En cours" (active sessions)
        - start_time <= now (started or starting soon)
        - end_time > now (not expired)

        Args:
            model_id: Model ID to search for

        Returns:
            List of session documents using this model

        Raises:
            AppException: If database query fails
        """
        try:
            now = datetime.now(timezone.utc)
            query = {
                "model_allocation": model_id,
                "status": "En cours",
                "start_time": {"$lte": now},
                "end_time": {"$gt": now}
            }

            sessions = list(self.mongo_access.sessions_collection.find(query))
            logger.debug(f"Found {len(sessions)} active sessions using model {model_id}")
            return sessions

        except PyMongoError as e:
            logger.error(f"Error querying sessions for model {model_id}: {e!s}")
            raise AppException(
                message="Failed to check session usage",
                log_details=f"Database error checking sessions: {e!s}"
            )
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: catch-all fallback for errors PyMongoError doesn't cover (AttributeError,
            # TypeError, etc.); client message stays generic, full detail kept in log_details
            logger.error(f"Unexpected error checking session usage: {e!s}")
            raise AppException(
                message="Failed to check session usage",
                log_details=f"Unexpected error: {e!s}"
            )

    def _update_json_config(self, model_id: str, is_active: bool):
        """
        Update models_config.json with new is_active state.

        Args:
            model_id: Model to update
            is_active: New state
        """
        if not os.path.exists(JSON_PATH):
            logger.error(f"JSON config not found: {JSON_PATH}")
            raise AppException(
                message="Configuration file not found",
                log_details=f"models_config.json missing at {JSON_PATH}"
            )

        try:
            with open(JSON_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)

            logger.debug(f"Loaded JSON config, type: {type(data)}")

            # Handle both array format and object format with "models" key
            found = False
            models_list = []

            if isinstance(data, list):
                # Format: direct array of models
                logger.debug(f"Config is array format with {len(data)} items")
                models_list = data
            elif isinstance(data, dict):
                if 'models' in data:
                    # Format: object with "models" key
                    logger.debug(f"Config is dict with 'models' key, {len(data['models'])} models")
                    models_list = data['models']
                else:
                    logger.error(f"Config dict has keys: {list(data.keys())}")
                    raise ValidationException(
                        message="Invalid configuration file structure",
                        log_details=f"Config file dict should have 'models' key. Has keys: {list(data.keys())}"
                    )
            else:
                raise ValidationException(
                    message="Invalid configuration file structure",
                    log_details=f"Config file should be array or object with 'models' key, got {type(data)}"
                )

            # Update model in the list
            for model in models_list:
                if isinstance(model, dict) and (model.get('model_id') == model_id or model.get('model_path') == model_id):
                    model['is_active'] = is_active
                    found = True
                    break

            if not found:
                raise ValidationException(
                    message=f"Model '{model_id}' not found in config file",
                    log_details=f"Model ID not found when updating JSON: {model_id}"
                )

            # Write back
            with open(JSON_PATH, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

            logger.info(f"Updated JSON config for model: {model_id}, is_active: {is_active}")

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {e!s}")
            raise AppException(
                message="Invalid configuration file format",
                log_details=f"JSON decode error: {e!s}"
            )
        except (FileNotFoundError, OSError) as e:
            logger.error(f"Error updating JSON config: {e!s}")
            raise

    def _trigger_sync(self):
        """
        Trigger sync_models_config.py --apply to sync JSON to MongoDB.
        """
        if not os.path.exists(SYNC_SCRIPT):
            logger.warning(f"Sync script not found: {SYNC_SCRIPT}")
            raise AppException(
                message="Sync script not found",
                log_details=f"sync_models_config.py missing at {SYNC_SCRIPT}"
            )

        try:
            # Run sync script with --apply
            env = os.environ.copy()
            # PYTHONPATH must point to /fastApiProject for app imports
            # Extract /fastApiProject from JSON_PATH which is /fastApiProject/app/connector/models_config.json
            app_root = os.path.dirname(os.path.dirname(os.path.dirname(JSON_PATH)))  # Get /fastApiProject
            env['PYTHONPATH'] = app_root

            result = subprocess.run(
                ['python', SYNC_SCRIPT, '--apply'],
                capture_output=True,
                check=False,
                text=True,
                timeout=30,
                env=env
            )

            if result.returncode != 0:
                error_msg = result.stderr or "Unknown error"
                logger.error(f"Sync script failed: {error_msg}")
                raise AppException(
                    message="Sync process failed",
                    log_details=f"Sync script returned {result.returncode}: {error_msg}"
                )

            logger.info("Sync completed successfully")
            logger.debug(f"Sync output: {result.stdout}")

        except subprocess.TimeoutExpired:
            logger.error("Sync script timed out")
            raise AppException(
                message="Sync process timed out",
                log_details="sync_models_config.py exceeded 30s timeout"
            )
        except (OSError, FileNotFoundError, subprocess.CalledProcessError) as e:
            logger.error(f"Error running sync script: {e!s}")
            raise AppException(
                message="Failed to trigger sync",
                log_details=str(e)
            )
