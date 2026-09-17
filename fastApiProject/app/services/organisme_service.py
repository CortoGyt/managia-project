"""
Service layer for Organisme CRUD operations.
Handles business logic and validation for organism management.
"""


from app.core.logger import get_logger
from app.crud.organismes_crud import OrganismeCRUD
from app.crud.users_crud import UserCRUD
from app.models.admin_assignment_model import AdminAssignmentCreate
from app.models.organismes_model import OrganismeUpdate
from app.models.users_model import UserCreate
from app.services.base import ServiceBase
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = get_logger(__name__)


class OrganismeService(ServiceBase):
    """Service for managing organismes with business logic and validation."""

    def __init__(self):
        super().__init__()
        self.crud = OrganismeCRUD()
        self.users_crud = UserCRUD()

    def create_organisme(self, org_data: dict) -> dict:
        """
        Create a new organisme and initialize default preferences.

        Args:
            org_data: Dictionary with organisme fields (nom, adresse, ville, code_postal, contact)

        Returns:
            dict: Created organisme with _id

        Raises:
            ValueError: If validation fails
            HTTPException: If database operation fails
        """
        try:
            # Create organisme in database
            result = self.crud.create_organisme(org_data)

            # Auto-create default preferences for new organization
            try:
                org_id = result.get("_id")
                if org_id:
                    # Note: Async preference creation handled in endpoint layer
                    logger.debug(f"Organisme created: {org_id}, preferences will be created by endpoint")
            except (PyMongoError, HTTPException):
                raise
            except (TypeError, AttributeError, KeyError) as e:
                logger.warning(f"Error processing organisme creation for {result.get('_id')}: {e}")

            return result
        except HTTPException:
            raise
        except DuplicateKeyError:
            logger.warning(f"Duplicate org_code attempted: {org_data.get('org_code')}")
            raise HTTPException(
                status_code=409,
                detail=f"Le code d'organisation '{org_data.get('org_code')}' est déjà utilisé, veuillez en choisir un autre."
            )
        except PyMongoError as e:
            logger.exception("Error creating organisme")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def get_organisme(self, org_id: str) -> dict | None:
        """
        Get organisme by ID.

        Args:
            org_id: ObjectId as string

        Returns:
            dict: Organisme data or None if not found
        """
        try:
            return self.crud.get_organisme(org_id)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error fetching organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def list_organismes(self) -> list[dict]:
        """
        List all organismes.

        Returns:
            List[dict]: All organismes
        """
        try:
            return self.crud.list_organismes()
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception("Error listing organismes")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def update_organisme(self, org_id: str, update_data: OrganismeUpdate) -> dict | None:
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
            update_dict = {}
            for k, v in update_data.model_dump().items():
                if v is not None:
                    update_dict[k] = v

            if not update_dict:
                return self.get_organisme(org_id)

            return self.crud.update_organisme(org_id, update_data)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error updating organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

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
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error deleting organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def search_organismes(self, query: str) -> list[dict]:
        """
        Search organismes by name or city.

        Args:
            query: Search string

        Returns:
            List[dict]: Matching organismes
        """
        try:
            return self.crud.search_organismes(query)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception("Error searching organismes")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def _link_existing_admin(self, org_id: str, admin_user_id: str) -> dict:
        """
        Link existing admin user to organisation.

        Args:
            org_id: Organisation ObjectId as string
            admin_user_id: Admin user ObjectId as string

        Returns:
            dict: Updated organisation

        Raises:
            ValueError: If user doesn't exist or is not admin role
            Exception: If database operation fails
        """
        try:
            # Validate user exists and has Admin role
            user = self.users_crud.get_user(admin_user_id)
            if not user:
                raise ValueError(f"Admin user not found: {admin_user_id}")

            if "Admin" not in user.get("roles", []) and "SuperAdmin" not in user.get("roles", []):
                raise ValueError(f"User {admin_user_id} does not have Admin or SuperAdmin role")

            # Get current org
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisation not found: {org_id}")

            # Add admin_id if not already present
            admin_ids = org.get("admin_ids", []) or []
            if admin_user_id not in admin_ids:
                admin_ids.append(admin_user_id)

            # Set as primary if first admin
            primary_admin_id = org.get("primary_admin_id")
            if not primary_admin_id:
                primary_admin_id = admin_user_id

            # Update org
            update_data = OrganismeUpdate(admin_ids=admin_ids, primary_admin_id=primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Admin {admin_user_id} linked to org {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error linking admin {admin_user_id} to org {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def _create_and_link_new_admin(self, org_id: str, admin_data: AdminAssignmentCreate) -> dict:
        """
        Create new admin user and link to organisation.

        Args:
            org_id: Organisation ObjectId as string
            admin_data: Admin creation payload (email, password, prenom, nom)

        Returns:
            dict: Updated organisation

        Raises:
            ValueError: If validation fails
            Exception: If database operation fails
        """
        try:
            # Create user with Admin role
            # AdminAssignmentCreate now guarantees prenom and nom exist
            user_create = UserCreate(
                email=admin_data.email,
                prenom=admin_data.prenom,
                nom=admin_data.nom,
                roles=["Admin"],
                organism_id=org_id,
                password=admin_data.password
            )

            # Create user
            created_user = self.users_crud.create_user(user_create)
            new_admin_id = str(created_user.get("_id"))

            logger.info(f"New admin created: {new_admin_id} for email {admin_data.email}")

            # Link to org
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisation not found: {org_id}")

            # Add admin_id
            admin_ids = org.get("admin_ids", []) or []
            admin_ids.append(new_admin_id)

            # Set as primary if first admin
            primary_admin_id = org.get("primary_admin_id") or new_admin_id

            # Update org
            update_data = OrganismeUpdate(admin_ids=admin_ids, primary_admin_id=primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"New admin {new_admin_id} linked to org {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error creating and linking admin to org {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def _validate_last_admin_protection(self, org_id: str, admin_id_to_remove: str) -> bool:
        """
        Check if removing admin would leave organisation with zero admins.

        Args:
            org_id: Organisation ObjectId as string
            admin_id_to_remove: Admin user ID to check removal for

        Returns:
            bool: True if removal allowed, False if would violate last-admin rule

        Raises:
            Exception: If database operation fails
        """
        try:
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisation not found: {org_id}")

            admin_ids = org.get("admin_ids", []) or []

            # If only one admin and trying to remove it, block
            if len(admin_ids) == 1 and admin_ids[0] == admin_id_to_remove:
                logger.warning(f"Attempt to remove last admin {admin_id_to_remove} from org {org_id}")
                return False

            return True

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error checking admin protection for org {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def add_admin_to_org(self, org_id: str, admin_user_id: str) -> dict:
        """
        Add existing admin to organisation (post-creation).

        Args:
            org_id: Organisation ObjectId as string
            admin_user_id: Admin user ObjectId as string

        Returns:
            dict: Updated organisation

        Raises:
            ValueError: If user doesn't exist or validation fails
            Exception: If database operation fails
        """
        try:
            return self._link_existing_admin(org_id, admin_user_id)
        except HTTPException:
            raise
        except (ValueError, PyMongoError) as e:
            if isinstance(e, ValueError):
                raise
            logger.exception("Error adding admin to org")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def link_existing_admin(self, org_id: str, admin_user_id: str) -> dict:
        """
        Public API: Link existing admin user to organisation.

        See _link_existing_admin() for detailed documentation and validation logic.

        Args:
            org_id: Organisation ObjectId as string
            admin_user_id: Admin user ObjectId as string

        Returns:
            dict: Updated organisation

        Raises:
            ValueError: If user doesn't exist or is not admin role
            HTTPException: If database operation fails
        """
        return self._link_existing_admin(org_id, admin_user_id)

    def remove_admin_from_org(self, org_id: str, admin_user_id: str) -> dict:
        """
        Remove admin from organisation with last-admin protection.

        Args:
            org_id: Organisation ObjectId as string
            admin_user_id: Admin user ObjectId as string

        Returns:
            dict: Updated organisation

        Raises:
            ValueError: If removal would violate last-admin rule
            Exception: If database operation fails
        """
        try:
            # Check last-admin protection
            if not self._validate_last_admin_protection(org_id, admin_user_id):
                raise ValueError("Cannot remove last admin from organisation")

            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisation not found: {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            if admin_user_id not in admin_ids:
                raise ValueError(f"Admin {admin_user_id} not linked to organisation {org_id}")

            # Remove admin
            admin_ids.remove(admin_user_id)

            # If primary admin removed, transfer to first remaining admin
            primary_admin_id = org.get("primary_admin_id")
            if primary_admin_id == admin_user_id and admin_ids:
                primary_admin_id = admin_ids[0]
            elif not admin_ids:
                primary_admin_id = None

            # Update org
            update_data = OrganismeUpdate(admin_ids=admin_ids, primary_admin_id=primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Admin {admin_user_id} removed from org {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error removing admin from org {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def transfer_primary_admin(self, org_id: str, new_primary_admin_id: str) -> dict:
        """
        Transfer primary admin role to different admin.

        Args:
            org_id: Organisation ObjectId as string
            new_primary_admin_id: Admin user ObjectId as string

        Returns:
            dict: Updated organisation

        Raises:
            ValueError: If new primary admin not linked to org
            Exception: If database operation fails
        """
        try:
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisation not found: {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            if new_primary_admin_id not in admin_ids:
                raise ValueError(f"Admin {new_primary_admin_id} not linked to organisation {org_id}")

            # Update primary admin
            update_data = OrganismeUpdate(primary_admin_id=new_primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Primary admin transferred to {new_primary_admin_id} for org {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error transferring primary admin for org {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def get_org_admins(self, org_id: str) -> list[dict]:
        try:
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisation not found: {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            admins = []

            for admin_id in admin_ids:
                try:
                    admin = self.users_crud.get_user(admin_id)
                    if admin:
                        admin.pop("hashed_password", None)
                        admin["is_primary"] = admin_id == org.get("primary_admin_id")
                        admins.append(admin)
                except (PyMongoError, HTTPException):
                    raise
                except (TypeError, AttributeError, KeyError) as e:
                    logger.warning(f"Failed to fetch admin {admin_id}: {e}")
                    continue

            return admins
        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error fetching admins for org {org_id}")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")

    def list_eligible_admins(self) -> list[dict]:
        try:
            all_users = self.users_crud.get_all_users()
            eligible = []

            for user in all_users:
                if "Admin" in user.get("roles", []) or "SuperAdmin" in user.get("roles", []):
                    user.pop("hashed_password", None)
                    eligible.append(user)

            return eligible
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception("Error fetching eligible admins")
            raise HTTPException(status_code=500, detail=f"Database error: {e}")


# Singleton instance
organisme_service = OrganismeService()
