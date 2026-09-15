import json
from datetime import datetime, timezone

from app.core.cache import cache
from app.core.config import load_model_config
from app.core.logger import get_logger
from app.crud.base_crud import BaseCRUD
from app.utils.id_utils import to_object_id
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class PreferenceCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.preference_collection

    def get_preference(self, org_id: str) -> dict | None:
        """Get org preference doc. Returns None if not found.

        Args:
            org_id: Organization ID as string

        Returns:
            Preference document or None
        """
        try:
            # Convert org_id to ObjectId for consistent database queries (Option C)
            org_id_obj = to_object_id(org_id)
            pref = self.db.find_one({"organism_id": org_id_obj})
            return self._serialize(pref)
        except ValueError as e:
            logger.error(f"Invalid org_id format {org_id}: {e}")
            return None
        except PyMongoError as e:
            logger.error(f"Error fetching preference for org {org_id}: {type(e).__name__}: {e}")
            return None

    def create_or_update_preference(self, org_id: str, allowed_models: list[str]) -> dict | None:
        """Upsert preference doc.

        Args:
            org_id: Organization ID as string
            allowed_models: List of allowed model IDs

        Returns:
            Updated preference document or None
        """
        try:
            now = datetime.now(timezone.utc)
            # Convert org_id to ObjectId for consistent database storage (Option C)
            org_id_obj = to_object_id(org_id)
            pref = self.db.find_one_and_update(
                {"organism_id": org_id_obj},
                {
                    "$set": {
                        "allowed_models": allowed_models,
                        "updated_at": now
                    },
                    "$setOnInsert": {
                        "organism_id": org_id_obj,  # Ensure stored as ObjectId
                        "created_at": now
                    }
                },
                upsert=True,
                return_document=True
            )
            return self._serialize(pref)
        except ValueError as e:
            logger.error(f"Invalid org_id format {org_id}: {e}")
            return None
        except PyMongoError as e:
            logger.error(f"Error creating/updating preference for org {org_id}: {type(e).__name__}: {e}")
            return None

    def delete_preference(self, org_id: str) -> bool:
        """Delete preference document for organization.

        Args:
            org_id: Organization ID as string

        Returns:
            True if a document was deleted, False otherwise
        """
        try:
            # Convert org_id to ObjectId for consistent database queries
            org_id_obj = to_object_id(org_id)
            result = self.db.delete_one({"organism_id": org_id_obj})
            return result.deleted_count > 0
        except ValueError as e:
            logger.error(f"Invalid org_id format {org_id}: {e}")
            return False
        except PyMongoError as e:
            logger.error(f"Error deleting preference for org {org_id}: {type(e).__name__}: {e}")
            return False

    def get_allowed_models_for_org_sync(self, org_id: str) -> list[str]:
        """Get allowed models synchronously (cache → DB → defaults).

        Used by sync contexts (e.g., session_service.py).
        This is the core logic; async version delegates to this.

        Args:
            org_id: Organization ID as string

        Returns:
            List of allowed model IDs. Empty list if no preferences and defaults unavailable.
        """
        # 1. Try cache first
        cached = cache.get_allowed_models(org_id)
        if cached:
            logger.debug(f"Cache HIT for org {org_id}")
            return cached

        # 2. DB miss → query DB (sync)
        pref = self.get_preference(org_id)
        if pref:
            models = pref["allowed_models"]
            cache.set_allowed_models(org_id, models)
            logger.debug(f"Cache MISS, loaded from DB for org {org_id}")
            return models

        # 3. No doc → use defaults
        try:
            config = load_model_config()
            defaults = []
            for model_list in config["defaults"].values():
                defaults.extend(model_list)

            # If no defaults from file, try loading all active models from DB
            if not defaults:
                try:
                    models = self.mongo_access.models_config_collection.find({"is_active": True})
                    defaults = []
                    for m in models:
                        if m.get("model_id"):
                            defaults.append(m.get("model_id"))
                    logger.info(f"No defaults in config file, loaded {len(defaults)} active models from DB")
                except PyMongoError as db_e:
                    logger.warning(f"Could not load models from DB: {type(db_e).__name__}: {db_e}")

            cache.set_allowed_models(org_id, defaults)
            logger.info(f"No preferences for org {org_id}, using defaults: {defaults}")
            return defaults
        except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error loading defaults for org {org_id}: {type(e).__name__}: {e}")
            return []

    async def get_allowed_models_for_org(self, org_id: str) -> list[str]:
        """Get allowed models asynchronously (cache → DB → defaults).

        Async wrapper around get_allowed_models_for_org_sync.
        Used by async contexts (e.g., middleware).
        """
        return self.get_allowed_models_for_org_sync(org_id)


# Singleton instance
preferences_crud = PreferenceCRUD()
