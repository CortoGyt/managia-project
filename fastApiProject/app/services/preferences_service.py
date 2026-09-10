"""
Service layer for organization model preferences.
Handles business logic for preference management.
"""

import json

from app.core.cache import cache
from app.core.config import load_model_config
from app.core.logger import get_logger
from app.crud.preferences_crud import preferences_crud
from app.services.base import ServiceBase
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class PreferencesService(ServiceBase):
    """Service for managing organization model preferences."""

    def __init__(self):
        super().__init__()
        self.crud = preferences_crud
        self.cache = cache

    async def get_org_preferences(self, org_id: str) -> dict:
        """
        Get organization's allowed models preference.

        Args:
            org_id: Organization ID

        Returns:
            dict: {organism_id, allowed_models, created_at, updated_at}
                 Returns defaults if no preference exists
        """
        try:
            pref = self.crud.get_preference(org_id)
            if pref:
                return {
                    "organism_id": pref["organism_id"],
                    "allowed_models": pref["allowed_models"],
                    "created_at": pref.get("created_at"),
                    "updated_at": pref.get("updated_at"),
                }

            # Return defaults if no preference doc exists
            config = load_model_config()
            # Flatten defaults from all types
            defaults = config.get("defaults", {})
            default_models = []
            for model_list in defaults.values():
                default_models.extend(model_list)
            return {
                "organism_id": org_id,
                "allowed_models": default_models,
                "created_at": None,
                "updated_at": None,
            }
        except (PyMongoError, json.JSONDecodeError, FileNotFoundError) as e:
            logger.error(f"Error fetching preferences for org {org_id}: {e}")
            raise

    async def update_org_preferences(self, org_id: str, allowed_models: list[str]) -> dict:
        """
        Update allowed models for an organization.

        Args:
            org_id: Organization ID
            allowed_models: List of model IDs allowed for this organization

        Returns:
            dict: Updated preference document

        Raises:
            ValueError: If invalid models are provided
        """
        try:
            config = load_model_config()
            all_valid_models = set()
            for model in config.get("models", []):
                all_valid_models.add(model["model_id"])

            # If no models in config, try loading from database (for CI/test environments)
            if not all_valid_models:
                try:
                    models_col = self.get_collection("models_config_db")
                    models = models_col.find({"is_active": True})
                    all_valid_models = set()
                    for m in models:
                        if m.get("model_id"):
                            all_valid_models.add(m.get("model_id"))
                    logger.info(f"No models in config, loaded {len(all_valid_models)} active models from DB for validation")
                except PyMongoError as db_e:
                    logger.warning(f"Could not load models from DB for validation: {type(db_e).__name__} - {db_e}")

            invalid_models = set(allowed_models) - all_valid_models
            if invalid_models:
                raise ValueError(f"Invalid models: {invalid_models}")

            result = self.crud.create_or_update_preference(org_id, allowed_models)

            self.cache.invalidate(org_id)
            logger.info(f"Updated preferences for org {org_id}: {allowed_models}")

            return {
                "organism_id": result["organism_id"],
                "allowed_models": result["allowed_models"],
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
            }
        except PyMongoError as e:
            logger.error(f"Error updating preferences for org {org_id}: {e}")
            raise

    async def create_default_preferences(self, org_id: str) -> dict:
        """
        Create default preference document for new organization.
        Sets allowed_models to all available models from config.

        Args:
            org_id: Organization ID

        Returns:
            dict: Created preference document
        """
        try:
            config = load_model_config()
            # Flatten defaults from all types
            defaults = config.get("defaults", {})
            default_models = []
            for model_list in defaults.values():
                default_models.extend(model_list)

            # Create in DB
            result = self.crud.create_or_update_preference(org_id, default_models)

            # Set in cache
            self.cache.set_allowed_models(org_id, default_models)
            logger.info(f"Created default preferences for org {org_id}: {default_models}")

            return {
                "organism_id": result["organism_id"],
                "allowed_models": result["allowed_models"],
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
            }
        except (PyMongoError, json.JSONDecodeError, FileNotFoundError) as e:
            logger.error(f"Error creating default preferences for org {org_id}: {e}")
            raise

    async def delete_org_preferences(self, org_id: str) -> bool:
        """
        Delete preference document for organization.

        Args:
            org_id: Organization ID

        Returns:
            bool: True if a document was deleted, False otherwise
        """
        try:
            deleted = self.crud.delete_preference(org_id)
            self.cache.invalidate(org_id)
            if deleted:
                logger.info(f"Deleted preferences for org {org_id}")
            return deleted
        except PyMongoError as e:
            logger.error(f"Error deleting preferences for org {org_id}: {e}")
            return False


# Singleton instance
preferences_service = PreferencesService()
