from typing import List, Optional
from datetime import datetime
from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import PyMongoError

from app.models.group_model import GroupCreate, GroupDisplay, GroupUpdate, GroupInDB
from app.services.base import ServiceBase
from app.core.logger import get_logger
from fastapi import HTTPException

logger = get_logger(__name__)


class GroupService(ServiceBase):
    """
    Group management service with transaction support.

    REFACTORED: Now extends ServiceBase for consistent MongoDB access.
    - Inherits self.db, self.client from ServiceBase
    - Uses self.client for transaction support (self.client.start_session())
    """
    def __init__(self):
        super().__init__()
        # Collection references set up via self.db (inherited from ServiceBase)
        self.groups_col = self.db.group_db
        self.users_col = self.db.users_db

    def create_group(self, group_data: GroupCreate) -> GroupDisplay:
        """
        Create group with transaction support (with fallback).

        Validation:
        - organism_id must exist in organisme_db

        TRANSACTION: Wrapped for atomicity, falls back to non-transactional if replica set unavailable

        Args:
            group_data: GroupCreate model

        Returns:
            GroupDisplay with created group ID
        """
        logger.info(f"Creating group: {group_data.name} for organism {group_data.organism_id}")

        def _create_group_logic(session_obj=None):
            """Inner function that can execute with or without transaction."""
            # Validate organism exists
            organism = self.db.organismes_db.find_one(
                {"_id": ObjectId(group_data.organism_id)},
                session=session_obj
            )
            if not organism:
                raise HTTPException(
                    status_code=404,
                    detail=f"Organization '{group_data.organism_id}' not found"
                )

            # Create group document
            group_doc = {
                "name": group_data.name,
                "organism_id": group_data.organism_id,
                "membres": [],
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
            }

            result = self.groups_col.insert_one(group_doc, session=session_obj)
            group_doc["_id"] = str(result.inserted_id)

            logger.info(f"Group created successfully: {result.inserted_id}")
            return GroupDisplay(**group_doc)

        try:
            # Try with transaction first
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    return _create_group_logic(session_obj)
        except Exception as tx_error:
            # INTENTIONAL: Broad exception catch for transaction fallback pattern
            # If transaction fails (e.g., no replica set), retry without transaction
            # We inspect the error message to determine if it's transaction-related
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Transaction failed, retrying without transaction: {tx_error}")
                try:
                    return _create_group_logic(None)
                except HTTPException:
                    raise
                except Exception as e:
                    # INTENTIONAL: Catch all exceptions from non-transactional fallback
                    # to provide comprehensive error reporting
                    logger.exception(f"Error creating group (non-transactional): {e}")
                    raise HTTPException(status_code=500, detail=f"Failed to create group: {str(e)}")
            else:
                # Re-raise if it's not a transaction error
                if isinstance(tx_error, HTTPException):
                    raise
                logger.exception(f"Error creating group: {tx_error}")
                raise HTTPException(status_code=500, detail=f"Failed to create group: {str(tx_error)}")

    def add_group(self, organism_id: str, name: str) -> GroupDisplay:
        """
        Convenience wrapper for creating a group.

        This method is used by the REST endpoint to create a group by organism_id and name.

        Args:
            organism_id: Organization ID (as string)
            name: Group name

        Returns:
            GroupDisplay with created group
        """
        group_data = GroupCreate(organism_id=organism_id, name=name)
        return self.create_group(group_data)

    def get_group(self, group_id: str) -> GroupDisplay:
        """Get single group by ID"""
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        group = self.groups_col.find_one({"_id": obj_id})
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")

        return GroupDisplay(**{**group, "_id": str(group["_id"])})

    def get_all_groups(self, organism_id: Optional[str] = None) -> List[GroupDisplay]:
        """
        Get groups with optional organism filtering.

        Args:
            organism_id: Filter by organism_id

        Returns:
            List of GroupDisplay objects
        """
        query = {}
        if organism_id:
            query["organism_id"] = organism_id

        groups = list(self.groups_col.find(query))
        result = []
        for g in groups:
            try:
                # Ensure all required fields are present
                if 'name' not in g:
                    logger.warning(f"Skipping group {g.get('_id')} - missing 'name' field")
                    continue
                result.append(GroupDisplay(**{**g, "_id": str(g["_id"])}))
            except Exception as e:
                logger.error(f"Error processing group {g.get('_id')}: {str(e)}")
                continue
        return result

    def list_groups(self, organism_id: str) -> List[GroupDisplay]:
        """Compatibility wrapper used by organismes endpoint."""
        return self.get_all_groups(organism_id)

    def delete_group_by_name(self, organism_id: str, group_name: str) -> bool:
        """Delete group by organization and name. Returns True if deleted."""
        result = self.groups_col.delete_one({"organism_id": organism_id, "name": group_name})
        return result.deleted_count > 0

    def update_group(self, group_id: str, update_data: GroupUpdate) -> GroupDisplay:
        """
        Update group fields (immutable: organism_id).

        Updates: name, membres

        TRANSACTION: Wrapped for atomicity with fallback

        Args:
            group_id: Group MongoDB ID
            update_data: GroupUpdate model with optional fields

        Returns:
            Updated GroupDisplay
        """
        logger.info(f"Updating group: {group_id}")

        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        # Build update dict with only provided fields
        update_dict = {}
        if update_data.name is not None:
            update_dict["name"] = update_data.name
        if update_data.membres is not None:
            update_dict["membres"] = update_data.membres

        if not update_dict:
            # No fields to update
            group = self.groups_col.find_one({"_id": obj_id})
            if not group:
                raise HTTPException(status_code=404, detail="Group not found")
            return GroupDisplay(**{**group, "_id": str(group["_id"])})

        update_dict["updated_at"] = datetime.utcnow()

        def _update_group_logic(session_obj=None):
            """Inner function that can execute with or without transaction."""
            result = self.groups_col.find_one_and_update(
                {"_id": obj_id},
                {"$set": update_dict},
                return_document=True,
                session=session_obj
            )

            if not result:
                raise HTTPException(status_code=404, detail="Group not found")

            logger.info(f"Group updated: {group_id}")
            return GroupDisplay(**{**result, "_id": str(result["_id"])})

        try:
            # Try with transaction first
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    return _update_group_logic(session_obj)
        except Exception as tx_error:            # INTENTIONAL: Broad exception catch for transaction fallback pattern            # INTENTIONAL: Broad exception catch for transaction fallback pattern
            # If transaction fails (e.g., no replica set), retry without transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Transaction failed, retrying without transaction: {tx_error}")
                return _update_group_logic()
            raise

    def delete_group(self, group_id: str) -> dict:
        """
        Delete group by ID.

        TRANSACTION: Wrapped for atomicity

        Args:
            group_id: Group MongoDB ID

        Returns:
            Confirmation dict
        """
        logger.info(f"Deleting group: {group_id}")

        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        try:
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    result = self.groups_col.delete_one({"_id": obj_id}, session=session_obj)

                    if result.deleted_count == 0:
                        raise HTTPException(status_code=404, detail="Group not found")

                    logger.info(f"Group deleted: {group_id}")
                    return {"message": f"Group {group_id} deleted successfully"}

        except HTTPException:
            raise
        except Exception as e:
            # INTENTIONAL: Broad catch for transaction fallback error handling
            # Log and re-raise with proper HTTP error response
            logger.exception(f"Error deleting group {group_id}: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to delete group: {str(e)}")

    # MEMBER MANAGEMENT

    def add_member(self, group_id: str, user_id: str) -> GroupDisplay:
        """
        Add user to group.

        VALIDATION:
        - group_id must exist
        - user_id must exist in users_db
        - Prevent duplicate: user already in group returns idempotent response

        TRANSACTION: Wrapped for atomicity

        Args:
            group_id: Group MongoDB ID
            user_id: User MongoDB ID (string or ObjectId)

        Returns:
            Updated GroupDisplay
        """
        logger.info(f"Adding member {user_id} to group {group_id}")

        try:
            group_obj_id = ObjectId(group_id)
            user_obj_id = ObjectId(user_id) if isinstance(user_id, str) else user_id
            user_id_str = str(user_obj_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group or user ID format")

        try:
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    # Validate group exists
                    group = self.groups_col.find_one(
                        {"_id": group_obj_id},
                        session=session_obj
                    )
                    if not group:
                        raise HTTPException(status_code=404, detail="Group not found")

                    # Validate user exists
                    user = self.users_col.find_one(
                        {"_id": user_obj_id},
                        session=session_obj
                    )
                    if not user:
                        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found")

                    # Idempotence check: user already in group
                    if user_id_str in group.get("membres", []):
                        logger.warning(f"User {user_id} already in group {group_id} (idempotent)")
                        return GroupDisplay(**{**group, "_id": str(group["_id"])})

                    # Add member
                    result = self.groups_col.find_one_and_update(
                        {"_id": group_obj_id},
                        {
                            "$push": {"membres": user_id_str},
                            "$set": {"updated_at": datetime.utcnow()}
                        },
                        return_document=True,
                        session=session_obj
                    )

                    logger.info(f"Member added to group: {user_id} -> {group_id}")
                    return GroupDisplay(**{**result, "_id": str(result["_id"])})

        except HTTPException:
            raise
        except Exception as e:
            # INTENTIONAL: Broad catch for transaction fallback error handling
            # Log and re-raise with proper HTTP error response
            logger.exception(f"Error adding member to group: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to add member: {str(e)}")

    def remove_member(self, group_id: str, user_id: str) -> GroupDisplay:
        """
        Remove user from group.

        Idempotence: If user not in group, returns current group state.

        TRANSACTION: Wrapped for atomicity

        Args:
            group_id: Group MongoDB ID
            user_id: User MongoDB ID (string or ObjectId)

        Returns:
            Updated GroupDisplay
        """
        logger.info(f"Removing member {user_id} from group {group_id}")

        try:
            group_obj_id = ObjectId(group_id)
            user_obj_id = ObjectId(user_id) if isinstance(user_id, str) else user_id
            user_id_str = str(user_obj_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group or user ID format")

        try:
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    # Remove member
                    result = self.groups_col.find_one_and_update(
                        {"_id": group_obj_id},
                        {
                            "$pull": {"membres": user_id_str},
                            "$set": {"updated_at": datetime.utcnow()}
                        },
                        return_document=True,
                        session=session_obj
                    )

                    if not result:
                        raise HTTPException(status_code=404, detail="Group not found")

                    logger.info(f"Member removed from group: {user_id} <- {group_id}")
                    return GroupDisplay(**{**result, "_id": str(result["_id"])})

        except HTTPException:
            raise
        except Exception as e:
            # INTENTIONAL: Broad catch for transaction fallback error handling
            # Log and re-raise with proper HTTP error response
            logger.exception(f"Error removing member from group: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to remove member: {str(e)}")

    def get_members(self, group_id: str) -> dict:
        """
        Get all members of a group.

        Returns member IDs as strings.

        Args:
            group_id: Group MongoDB ID

        Returns:
            Dict with group_id and membres list
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        group = self.groups_col.find_one({"_id": obj_id}, {"membres": 1})
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")

        return {
            "group_id": str(obj_id),
            "membres": group.get("membres", [])
        }

    def list_members(self, group_id: str) -> List[dict]:
        """
        Get all members of a group with user details.

        Returns list of user documents (minimal fields).

        Args:
            group_id: Group MongoDB ID

        Returns:
            List of user objects with _id, email, name fields
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        group = self.groups_col.find_one({"_id": obj_id}, {"membres": 1})
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")

        membre_ids = group.get("membres", [])
        if not membre_ids:
            return []

        # Convert string IDs to ObjectIds for query
        try:
            obj_ids = [ObjectId(mid) for mid in membre_ids]
        except (InvalidId, TypeError):
            logger.warning(f"Invalid user ID in groupe {group_id}: {membre_ids}")
            return []

        # Fetch user details
        users = list(self.users_col.find(
            {"_id": {"$in": obj_ids}},
            {"_id": 1, "email": 1, "nom": 1, "prenom": 1, "roles": 1}
        ))

        return [
            {
                "id": str(u["_id"]),
                "email": u.get("email"),
                "name": f"{(u.get('prenom') or '')} {(u.get('nom') or '')}".strip() or u.get("email", "Unknown"),
                "roles": u.get("roles", [])
            }
            for u in users
        ]
