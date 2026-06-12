"""
Service layer for Organisme CRUD operations.
Handles business logic and validation for organism management.
"""

from typing import List, Optional
from app.crud.organismes_crud import OrganismeCRUD
from app.models.organismes_model import Organisme, OrganismeUpdate
from app.services.preferences_service import preferences_service
from app.core.logger import get_logger

logger = get_logger(__name__)


class OrganismeService:
    """Service for managing organismes with business logic and validation."""

    def __init__(self):
        self.crud = OrganismeCRUD()

    def create_organisme(self, org_data: dict) -> dict:
        """
        Create a new organisme and initialize default preferences.

        Args:
            org_data: Dictionary with organisme fields (nom, adresse, ville, code_postal, contact)

        Returns:
            dict: Created organisme with _id

        Raises:
            ValueError: If validation fails
            Exception: If database operation fails
        """
        try:
            # Create organisme in database
            result = self.crud.create_organisme(org_data)

            # Auto-create default preferences for new organization
            try:
                org_id = result.get("_id")
                if org_id:
                    preferences_service.create_default_preferences(org_id)
                    logger.info(f"Default preferences created for new org: {org_id}")
            except Exception as e:
                logger.warning(f"Failed to create default preferences for org {result.get('_id')}: {e}")

            return result
        except Exception as e:
            logger.error(f"Error creating organisme: {e}")
            raise

    def get_organisme(self, org_id: str) -> Optional[dict]:
        """
        Get organisme by ID.

        Args:
            org_id: ObjectId as string

        Returns:
            dict: Organisme data or None if not found
        """
        try:
            return self.crud.get_organisme(org_id)
        except Exception as e:
            logger.error(f"Error fetching organisme {org_id}: {e}")
            raise

    def list_organismes(self) -> List[dict]:
        """
        List all organismes.

        Returns:
            List[dict]: All organismes
        """
        try:
            return self.crud.list_organismes()
        except Exception as e:
            logger.error(f"Error listing organismes: {e}")
            raise

    def update_organisme(self, org_id: str, update_data: OrganismeUpdate) -> Optional[dict]:
        """
        Update organisme by ID.

        Args:
            org_id: ObjectId as string
            update_data: Fields to update

        Returns:
            dict: Updated organisme or None if not found
        """
        try:
            # Filter out None values to only update provided fields
            update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}

            if not update_dict:
                return self.get_organisme(org_id)

            return self.crud.update_organisme(org_id, update_data)
        except Exception as e:
            logger.error(f"Error updating organisme {org_id}: {e}")
            raise

    def delete_organisme(self, org_id: str) -> dict:
        """
        Delete organisme by ID.

        Args:
            org_id: ObjectId as string

        Returns:
            dict: Result with deleted_count
        """
        try:
            return self.crud.delete_organisme(org_id)
        except Exception as e:
            logger.error(f"Error deleting organisme {org_id}: {e}")
            raise

    def search_organismes(self, query: str) -> List[dict]:
        """
        Search organismes by name or city.

        Args:
            query: Search string

        Returns:
            List[dict]: Matching organismes
        """
        try:
            return self.crud.search_organismes(query)
        except Exception as e:
            logger.error(f"Error searching organismes: {e}")
            raise


# Singleton instance
organisme_service = OrganismeService()
