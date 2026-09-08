from typing import List, Optional
from datetime import datetime
from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import PyMongoError

from app.models.group_model import GroupCreate, GroupDisplay, GroupUpdate, GroupInDB
from app.models.users_model import UserDisplay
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

    def _get_visible_group_query(self, current_user: Optional[UserDisplay]) -> dict:
        """
        Build a MongoDB query filter based on user role for group visibility.

        Access control (PHASE 1 - WAVE A SCOPING):
        - SuperAdmin: sees all groups (no filter)
        - Admin: sees only groups in their organization_id
        - Formé: sees only groups where they appear in membres
        - Other/Unknown: deny access (empty result set)

        Args:
            current_user: UserDisplay object with roles, id, organism_id

        Returns:
            MongoDB query dict (empty = unrestricted, specific query = filtered)
        """
        if not current_user:
            logger.warning("[_get_visible_group_query] No current_user provided, denying access")
            return {"_id": {"$exists": False}}

        roles = current_user.roles or []
        user_id = str(current_user.id) if current_user.id else None
        org_id = str(current_user.organism_id) if current_user.organism_id else None

        logger.debug(
            f"[_get_visible_group_query] user={current_user.email}, roles={roles}, "
            f"id={user_id}, org={org_id}"
        )

        if "SuperAdmin" in roles:
            logger.debug("  → SuperAdmin: no filter (sees all groups)")
            return {}

        if "Admin" in roles:
            logger.debug(f"  → Admin: filter by organization_id={org_id}")
            return {"organism_id": org_id}

        if "Formateur" in roles:
            logger.debug(f"  → Formateur: filter by groups linked to their sessions (En cours or Terminé)")
            if not user_id:
                logger.warning("  → Formateur has no user ID, denying access")
                return {"_id": {"$exists": False}}
            group_ids = self._get_formateur_group_ids(user_id)
            if not group_ids:
                logger.debug("  → Formateur has no sessions, denying access")
                return {"_id": {"$exists": False}}
            obj_ids = []
            for group_id in group_ids:
                try:
                    obj_ids.append(ObjectId(group_id))
                except (InvalidId, TypeError):
                    logger.warning(f"  → Invalid group_id found in session data: {group_id}")
            if not obj_ids:
                return {"_id": {"$exists": False}}
            return {"_id": {"$in": obj_ids}}

        if "Formé" in roles:
            logger.debug(f"  → Formé: filter by groupe membership (user in membres list)")
            if not user_id:
                logger.warning("  → Formé has no user ID, denying access")
                return {"_id": {"$exists": False}}
            return {"membres": {"$in": [user_id]}}

        logger.warning(f"  → Unknown roles: {roles}, denying access (empty result)")
        return {"_id": {"$exists": False}}

    def _get_formateur_group_ids(self, formateur_id: str) -> List[str]:
        """
        Return the distinct group_id values linked to this Formateur's sessions.
        Access is permanent regardless of session status (En cours or Terminé) —
        confirmed product decision.
        """
        sessions = self.db.sessions_db.find({"formateur_id": formateur_id}, {"group_id": 1})
        group_ids = []
        for session in sessions:
            group_id = session.get("group_id")
            if group_id and group_id not in group_ids:
                group_ids.append(group_id)
        return group_ids

    def _scoped_id_query(self, obj_id: ObjectId, visibility_query: dict) -> dict:
        """
        Combine a specific document _id with a visibility filter.
        Some visibility filters (the Formateur case above) use "_id" as their
        own key. A naive {"_id": obj_id, **visibility_query} would let that key
        silently overwrite the requested id instead of narrowing it. When both
        sides use "_id", combine them with $and instead of merging the dict.
        """
        if "_id" in visibility_query:
            return {"$and": [{"_id": obj_id}, visibility_query]}
        combined = {"_id": obj_id}
        for key, value in visibility_query.items():
            combined[key] = value
        return combined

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

    def get_group(self, group_id: str, current_user: Optional[UserDisplay] = None) -> GroupDisplay:
        """Get single group by ID with role-based visibility check.

        Returns 404 if:
        - Group doesn't exist, OR
        - Group exists but current_user doesn't have permission to see it

        This prevents information leakage (no 403 vs 404 distinction).
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        roles = current_user.roles or [] if current_user else []

        # Build visibility query
        visibility_query = self._get_visible_group_query(current_user)

        # Combine: group ID + visibility constraints
        query = self._scoped_id_query(obj_id, visibility_query)

        logger.info(
            f"[get_group] user={current_user.email if current_user else 'none'}, roles={roles}, "
            f"group_id={group_id}"
        )

        group = self.groups_col.find_one(query)
        if not group:
            logger.info(f"  → Group not found or not visible to user")
            raise HTTPException(status_code=404, detail="Group not found")

        logger.info(f"  → Group found and visible")
        return GroupDisplay(**{**group, "_id": str(group["_id"])})

    def get_all_groups(self, organism_id: Optional[str] = None, current_user: Optional[UserDisplay] = None) -> List[GroupDisplay]:
        """
        Get groups with optional organism filtering and role-based visibility.

        PHASE 1 - WAVE A SCOPING:
        - SuperAdmin: sees all groups
        - Admin: sees only groups in their organization (organism_id param is overridden silently)
        - Formé: sees only groups where they are listed as a member

        Args:
            organism_id: Filter by organization_id (optional, Admin overrides if different)
            current_user: UserDisplay for RBAC (visibility filtering)

        Returns:
            List of GroupDisplay objects (filtered by visibility + optional org filter)
        """
        roles = current_user.roles or [] if current_user else []
        current_org = str(current_user.organism_id) if current_user and current_user.organism_id else None

        logger.info(
            f"[get_all_groups] user={current_user.email if current_user else 'none'}, "
            f"roles={roles}, requested_organism_id={organism_id}"
        )

        # ADMIN ORG-OVERRIDE: Match get_formaturs_by_organism pattern
        if current_user and "Admin" in roles and "SuperAdmin" not in roles:
            if organism_id and organism_id != current_org:
                logger.warning(
                    f"  Admin {current_user.email} attempted to access different org {organism_id}, "
                    f"using their own {current_org}"
                )
            organism_id = current_org

        # Build visibility query
        visibility_query = self._get_visible_group_query(current_user)

        # Combine filters
        query = {}
        if organism_id:
            query["organism_id"] = organism_id
        query.update(visibility_query)  # Add visibility constraints

        logger.debug(f"  → Final query: {query}")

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
        logger.info(f"  → Returned {len(result)} groups")
        return result

    def list_groups(self, organism_id: str, current_user: Optional[UserDisplay] = None) -> List[GroupDisplay]:
        """Compatibility wrapper used by organismes endpoint."""
        return self.get_all_groups(organism_id, current_user=current_user)

    def delete_group_by_name(self, organism_id: str, group_name: str) -> bool:
        """Delete group by organization and name. Returns True if deleted."""
        result = self.groups_col.delete_one({"organism_id": organism_id, "name": group_name})
        return result.deleted_count > 0

    def update_group(self, group_id: str, update_data: GroupUpdate, current_user: Optional[UserDisplay] = None) -> GroupDisplay:
        """
        Update group fields (immutable: organism_id).

        Updates: name, membres

        Access control: scoped the same way as get_group (SuperAdmin: any group,
        Admin: own organism, Formateur: groups linked to their sessions). Out-of-scope
        groups return 404, matching the group domain's no-leak convention.

        TRANSACTION: Wrapped for atomicity with fallback

        Args:
            group_id: Group MongoDB ID
            update_data: GroupUpdate model with optional fields
            current_user: UserDisplay for RBAC scoping

        Returns:
            Updated GroupDisplay
        """
        logger.info(f"Updating group: {group_id}")

        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        visibility_query = self._get_visible_group_query(current_user)
        scoped_query = self._scoped_id_query(obj_id, visibility_query)

        # Build update dict with only provided fields
        update_dict = {}
        if update_data.name is not None:
            update_dict["name"] = update_data.name
        if update_data.membres is not None:
            update_dict["membres"] = update_data.membres

        if not update_dict:
            # No fields to update
            group = self.groups_col.find_one(scoped_query)
            if not group:
                raise HTTPException(status_code=404, detail="Group not found")
            return GroupDisplay(**{**group, "_id": str(group["_id"])})

        update_dict["updated_at"] = datetime.utcnow()

        def _update_group_logic(session_obj=None):
            """Inner function that can execute with or without transaction."""
            result = self.groups_col.find_one_and_update(
                scoped_query,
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

    def delete_group(self, group_id: str, current_user: Optional[UserDisplay] = None) -> dict:
        """
        Delete group by ID.

        Access control: same scoping as get_group. A group outside current_user's
        scope is reported as 404, not exposing whether it exists.

        TRANSACTION: Wrapped for atomicity

        Args:
            group_id: Group MongoDB ID
            current_user: UserDisplay for RBAC scoping

        Returns:
            Confirmation dict
        """
        logger.info(f"Deleting group: {group_id}")

        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        visibility_query = self._get_visible_group_query(current_user)
        scoped_query = self._scoped_id_query(obj_id, visibility_query)

        try:
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    result = self.groups_col.delete_one(scoped_query, session=session_obj)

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

    def add_member(self, group_id: str, user_id: str, current_user: Optional[UserDisplay] = None) -> GroupDisplay:
        """
        Add user to group.

        VALIDATION:
        - group_id must exist and be within current_user's scope
        - user_id must exist in users_db
        - Prevent duplicate: user already in group returns idempotent response

        Access control: same scoping as get_group (SuperAdmin: any group, Admin:
        own organism, Formateur: groups linked to their sessions).

        TRANSACTION: Wrapped for atomicity

        Args:
            group_id: Group MongoDB ID
            user_id: User MongoDB ID (string or ObjectId)
            current_user: UserDisplay for RBAC scoping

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

        visibility_query = self._get_visible_group_query(current_user)
        scoped_query = self._scoped_id_query(group_obj_id, visibility_query)

        try:
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    # Validate group exists and is within current_user's scope
                    group = self.groups_col.find_one(
                        scoped_query,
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
                        scoped_query,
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

    def remove_member(self, group_id: str, user_id: str, current_user: Optional[UserDisplay] = None) -> GroupDisplay:
        """
        Remove user from group.

        Idempotence: If user not in group, returns current group state.

        Access control: same scoping as get_group.

        TRANSACTION: Wrapped for atomicity

        Args:
            group_id: Group MongoDB ID
            user_id: User MongoDB ID (string or ObjectId)
            current_user: UserDisplay for RBAC scoping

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

        visibility_query = self._get_visible_group_query(current_user)
        scoped_query = self._scoped_id_query(group_obj_id, visibility_query)

        try:
            with self.client.start_session() as session_obj:
                with session_obj.start_transaction():
                    # Remove member
                    result = self.groups_col.find_one_and_update(
                        scoped_query,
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

    def get_members(self, group_id: str, current_user: Optional[UserDisplay] = None) -> dict:
        """
        Get all members of a group with role-based visibility check.

        Returns member IDs as strings.

        Returns 404 if:
        - Group doesn't exist, OR
        - Group exists but current_user doesn't have permission to see it

        Args:
            group_id: Group MongoDB ID
            current_user: UserDisplay for RBAC

        Returns:
            Dict with group_id and membres list
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        roles = current_user.roles or [] if current_user else []

        # Build visibility query
        visibility_query = self._get_visible_group_query(current_user)

        # Combined query: group ID + visibility
        query = self._scoped_id_query(obj_id, visibility_query)

        logger.info(
            f"[get_members] user={current_user.email if current_user else 'none'}, roles={roles}, "
            f"group_id={group_id}"
        )

        group = self.groups_col.find_one(query, {"membres": 1})
        if not group:
            logger.info(f"  → Group not found or not visible to user")
            raise HTTPException(status_code=404, detail="Group not found")

        logger.info(f"  → Group found and visible")
        return {
            "group_id": str(obj_id),
            "membres": group.get("membres", [])
        }

    def list_members(self, group_id: str, current_user: Optional[UserDisplay] = None) -> List[dict]:
        """
        Get all members of a group with user details and role-based visibility check.

        Returns list of user documents (minimal fields).

        Returns 404 if:
        - Group doesn't exist, OR
        - Group exists but current_user doesn't have permission to see it

        Args:
            group_id: Group MongoDB ID
            current_user: UserDisplay for RBAC

        Returns:
            List of user objects with _id, email, name fields
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Invalid group ID format")

        roles = current_user.roles or [] if current_user else []

        # Build visibility query
        visibility_query = self._get_visible_group_query(current_user)

        # Combined query: group ID + visibility
        query = self._scoped_id_query(obj_id, visibility_query)

        logger.info(
            f"[list_members] user={current_user.email if current_user else 'none'}, roles={roles}, "
            f"group_id={group_id}"
        )

        group = self.groups_col.find_one(query, {"membres": 1})
        if not group:
            logger.info(f"  → Group not found or not visible to user")
            raise HTTPException(status_code=404, detail="Group not found")

        logger.info(f"  → Group found and visible")
        membre_ids = group.get("membres", [])
        if not membre_ids:
            return []

        # Convert string IDs to ObjectIds for query
        try:
            obj_ids = []
            for mid in membre_ids:
                obj_ids.append(ObjectId(mid))
        except (InvalidId, TypeError):
            logger.warning(f"Invalid user ID in groupe {group_id}: {membre_ids}")
            return []

        # Fetch user details
        users = list(self.users_col.find(
            {"_id": {"$in": obj_ids}},
            {"_id": 1, "email": 1, "nom": 1, "prenom": 1, "roles": 1}
        ))

        result = []
        for u in users:
            result.append({
                "id": str(u["_id"]),
                "email": u.get("email"),
                "name": f"{(u.get('prenom') or '')} {(u.get('nom') or '')}".strip() or u.get("email", "Unknown"),
                "roles": u.get("roles", [])
            })
        return result
