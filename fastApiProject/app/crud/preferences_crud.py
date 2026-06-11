from typing import List, Optional
from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId

from app.connector.connectorBDD import MongoAccess
from app.crud.base_crud import BaseCRUD
from app.core.cache import cache
from app.core.config import load_model_config
from app.core.logger import get_logger

logger = get_logger(__name__)


class PreferencesCRUD(BaseCRUD):
    def __init__(self):
        self.db = MongoAccess().preference_collection

    def get_preference(self, org_id: str) -> Optional[dict]:
        """Get org preference doc. Returns None if invalid ID or not found."""
        try:
            pref = self.db.find_one({"organism_id": ObjectId(org_id)})
            return self._serialize(pref)
        except InvalidId:
            logger.error(f"Invalid org_id format: {org_id}")
            return None
        except Exception as e:
            logger.error(f"Error fetching preference for org {org_id}: {e}")
            return None

    def create_or_update_preference(self, org_id: str, allowed_models: List[str]) -> Optional[dict]:
        """Upsert preference doc."""
        try:
            org_oid = ObjectId(org_id)
        except InvalidId:
            logger.error(f"Invalid org_id format: {org_id}")
            return None

        try:
            now = datetime.now(timezone.utc)
            pref = self.db.find_one_and_update(
                {"organism_id": org_oid},
                {
                    "$set": {
                        "allowed_models": allowed_models,
                        "updated_at": now
                    },
                    "$setOnInsert": {
                        "created_at": now
                    }
                },
                upsert=True,
                return_document=True
            )
            return self._serialize(pref)
        except Exception as e:
            logger.error(f"Error creating/updating preference for org {org_id}: {e}")
            return None

    async def get_allowed_models_for_org(self, org_id: str) -> List[str]:
        """Get allowed models (cache → DB → defaults)."""
        # 1. Try cache first
        cached = cache.get_allowed_models(org_id)
        if cached:
            logger.debug(f"Cache HIT for org {org_id}")
            return cached

        # 2. DB miss → query DB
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

            cache.set_allowed_models(org_id, defaults)
            logger.info(f"No preferences for org {org_id}, using defaults: {defaults}")
            return defaults
        except Exception as e:
            logger.error(f"Error loading defaults for org {org_id}: {e}")
            return []


# Singleton instance
preferences_crud = PreferencesCRUD()
