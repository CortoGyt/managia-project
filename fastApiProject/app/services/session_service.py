from datetime import datetime, timezone

from app.core.exceptions import ValidationException
from app.core.logger import get_logger
from app.crud.preferences_crud import preferences_crud
from app.models.session_model import SessionCreate, SessionDisplay, SessionUpdate
from app.services.base import ServiceBase, TransactionHelper
from fastapi import HTTPException, status
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class SessionService(ServiceBase):
    """

    CRITICAL CHANGES:
    - Reintroduced formateur_id (Phase 1.5): reference to user._id with Formateur role
    - formateur_name is now cached, server-derived from formateur_id (never client-submitted)
    - Made group_id REQUIRED (single link to all participants)
    - Added transaction support for atomicity
    - Added idempotence checks (prevent duplicate sessions)
    - Full CRUD with validation

    All operations now use MongoDB transactions (via session parameter):
    - If any step fails, entire operation rolls back
    - Requires Replica Set mode (--replSet rs0 in docker-compose)
    """
    def __init__(self):
        super().__init__()
        self.sessions_col = self.get_collection("sessions_db")
        self.groups_col = self.get_collection("group_db")
        self.users_col = self.get_collection("users_db")
        self.tx_helper = TransactionHelper(self.client)

    def create_session(self, session_data: SessionCreate, formateur_id: str | None = None, current_user=None) -> SessionDisplay:
        """
        Create session with validation and idempotence.

        VALIDATION:
        - formateur_id must exist in users_db and have role "Formateur"
        - group_id must exist in group_db
        - Prevent duplicate: session_name + formateur_id + group_id must be unique

        FORMATEUR NAME HANDLING:
        - Ignores client-submitted formateur_name (if any)
        - Looks up actual user record by formateur_id
        - Derives display name from user's prenom/nom or falls back to email
        - Stores derived name in session (read-only cache)

        ORG-SCOPING ENFORCEMENT:
        - If current_user is Admin (and not SuperAdmin): force session.organization_id = current_user.organism_id
        - If current_user is Formateur (and not Admin/SuperAdmin): raise 403 Forbidden (use template clone)
        - If current_user is SuperAdmin: allow any organization_id from session_data

        TRANSACTION:
        - Wrapped in MongoDB transaction for atomicity (with fallback if replica set unavailable)
        - If any validation or insert fails, rolls back

        Args:
            session_data: SessionCreate model (formateur_id required, formateur_name ignored)
            formateur_id: DEPRECATED (unused; formateur_id comes from session_data)
            current_user: Optional UserDisplay for RBAC enforcement

        Returns:
            SessionDisplay with created session ID
        """
        logger.info(f"Creating session: {session_data.session_name} for group {session_data.group_id}, formateur {session_data.formateur_id}")

        # ORG-SCOPING ENFORCEMENT (NEW)
        if current_user:
            roles = set(current_user.roles or [])

            # Formateur cannot create sessions directly
            if "Formateur" in roles and "Admin" not in roles and "SuperAdmin" not in roles:
                logger.warning(
                    f"[create_session] Access denied: Formateur {current_user.email} cannot create sessions directly. "
                    f"Must use /clone_template_to_session instead."
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Formateur role cannot create sessions directly. Use /clone_template_to_session to clone a template."
                )

            # Admin cannot create sessions in other organizations
            if "Admin" in roles and "SuperAdmin" not in roles:
                session_data.organization_id = current_user.organism_id
                logger.info(
                    f"[create_session] Admin {current_user.email} creating session in own org {current_user.organism_id}"
                )

        # MODEL ALLOCATION VALIDATION: Check against org preferences
        if session_data.model_allocation:
            allowed_models = preferences_crud.get_allowed_models_for_org_sync(session_data.organization_id)

            # Validate: all requested models must be in allowed_models
            invalid_models = set(session_data.model_allocation) - set(allowed_models)
            if invalid_models:
                logger.warning(
                    f"[create_session] Invalid models for org {session_data.organization_id}: {invalid_models}. "
                    f"Allowed: {allowed_models}"
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Model(s) not allowed for this organization: {', '.join(sorted(invalid_models))}"
                )

            logger.info(f"[create_session] Model allocation validated: {session_data.model_allocation}")

        def _create_session_logic(session_obj=None):
            """Inner function that can execute with or without transaction."""
            # Validate end_time > start_time
            if session_data.end_time <= session_data.start_time:
                raise ValidationException(
                    message=f"Session end time must be after start time. Got start={session_data.start_time}, end={session_data.end_time}",
                    log_details=f"Invalid session times: start_time={session_data.start_time}, end_time={session_data.end_time}"
                )

            # Validate formateur exists and has Formateur role
            formateur = self.users_col.find_one(
                {"_id": self._parse_id(session_data.formateur_id, "formateur_id")},
                session=session_obj
            )
            if not formateur:
                raise HTTPException(
                    status_code=404,
                    detail=f"Formateur user '{session_data.formateur_id}' not found"
                )

            # Check if user has Formateur role
            roles = formateur.get("roles", [])
            if "Formateur" not in roles:
                raise HTTPException(
                    status_code=403,
                    detail=f"User '{session_data.formateur_id}' does not have Formateur role. Has roles: {roles}"
                )

            # Derive formateur_name from user record
            prenom = (formateur.get("prenom") or "").strip()
            nom = (formateur.get("nom") or "").strip()
            email = (formateur.get("email") or "").strip()

            if prenom and nom:
                derived_name = f"{prenom} {nom}"
            elif prenom:
                derived_name = prenom
            elif nom:
                derived_name = nom
            else:
                derived_name = email

            logger.info(f"Derived formateur_name: {derived_name} from user {session_data.formateur_id}")

            # Validate group exists
            group = self.groups_col.find_one(
                {"_id": self._parse_id(session_data.group_id, "group_id")},
                session=session_obj
            )
            if not group:
                raise HTTPException(
                    status_code=404,
                    detail=f"Group '{session_data.group_id}' not found"
                )

            # Idempotence check: prevent duplicate sessions (use formateur_id now, not name)
            existing = self.sessions_col.find_one(
                {
                    "session_name": session_data.session_name,
                    "formateur_id": session_data.formateur_id,
                    "group_id": session_data.group_id,
                },
                session=session_obj
            )
            if existing:
                logger.warning(
                    f"Session already exists (idempotent): {session_data.session_name} "
                    f"formateur={session_data.formateur_id} group={session_data.group_id}"
                )
                return SessionDisplay(**self._serialize_doc(existing, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

            # Create session document
            session_doc = {
                "session_name": session_data.session_name,
                "description": session_data.description,
                "start_time": session_data.start_time,
                "end_time": session_data.end_time,
                "formateur_id": session_data.formateur_id,
                "formateur_name": derived_name,
                "organization_id": session_data.organization_id,
                "group_id": session_data.group_id,
                "model_allocation": session_data.model_allocation,
                "source_template_id": session_data.source_template_id,
                "status": session_data.status,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }

            result = self.sessions_col.insert_one(session_doc, session=session_obj)
            session_doc["_id"] = str(result.inserted_id)

            logger.info(f"Session created successfully: {result.inserted_id}")
            return SessionDisplay(**session_doc)

        try:
            # Try with transaction first
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _create_session_logic(session_obj)
        except ValidationException as ve:
            # Convert ValidationException to HTTPException
            logger.warning(f"Validation error during session creation: {ve.log_details}")
            raise ve.to_http_exception()
        except PyMongoError as tx_error:
            # If transaction fails (e.g., no replica set), retry without transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Transaction failed, retrying without transaction: {tx_error}")
                try:
                    return _create_session_logic(None)
                except ValidationException as ve:
                    logger.warning(f"Validation error during session creation: {ve.log_details}")
                    raise ve.to_http_exception()
                except HTTPException:
                    raise
                except PyMongoError as e:
                    logger.exception("Error creating session (non-transactional)")
                    raise HTTPException(status_code=500, detail=f"Failed to create session: {e!s}")
            else:
                # Re-raise if it's not a transaction error
                if isinstance(tx_error, HTTPException):
                    raise
                logger.exception("Error creating session")
            raise HTTPException(status_code=500, detail=f"Failed to create session: {tx_error!s}")

    def _get_visible_session_query(self, current_user) -> dict:
        """
        Build a MongoDB query filter based on user role for session visibility.

        Access control (PHASE 1-SCOPING):
        - SuperAdmin: sees all sessions (no filter)
        - Admin: sees only sessions in their organization_id
        - Formateur: sees only sessions where formateur_id == current_user.id
        - Formé: sees only sessions where user is in group.membres for that session's group_id

        Args:
            current_user: UserDisplay object with roles, id, organism_id

        Returns:
            MongoDB query dict (empty = unrestricted, specific query = filtered)
        """

        roles = current_user.roles or []
        user_id = str(current_user.id)
        org_id = str(current_user.organism_id) if current_user.organism_id else None

        logger.debug(
            f"[_get_visible_session_query] user={current_user.email}, roles={roles}, "
            f"id={user_id}, org={org_id}"
        )

        if "SuperAdmin" in roles:
            logger.debug("  → SuperAdmin: no filter (sees all)")
            return {}

        if "Admin" in roles:
            logger.debug(f"  → Admin: filter by organization_id={org_id}")
            return {"organization_id": org_id}

        if "Formateur" in roles:
            logger.debug(f"  → Formateur: filter by formateur_id={user_id}")
            return {"formateur_id": user_id}

        if "Formé" in roles:
            # Formé sees sessions for groups where they're a member
            # Fetch all groups where current_user is in membres
            groups = list(
                self.groups_col.find(
                    {"membres": {"$in": [user_id]}},
                    {"_id": 1}
                )
            )
            group_ids = []
            for g in groups:
                group_ids.append(str(g["_id"]))
            logger.debug(
                f"  → Formé: filter by group_ids (user in {len(groups)} groups): {group_ids}"
            )
            if not group_ids:
                # Formé not in any group: empty query matches nothing
                return {"_id": {"$exists": False}}
            return {"group_id": {"$in": group_ids}}

        logger.warning(f"  → Unknown roles: {roles}, denying access (empty result)")
        return {"_id": {"$exists": False}}

    def get_session(self, current_user, session_id: str) -> SessionDisplay:
        """
        Get single session by ID with role-based visibility check.

        Returns 404 if:
        - Session doesn't exist, OR
        - Session exists but current_user doesn't have permission to see it

        This prevents information leakage (no 403 vs 404 distinction).

        Args:
            current_user: UserDisplay object (includes roles, id, organism_id)
            session_id: Session MongoDB ID

        Returns:
            SessionDisplay if visible
            Raises HTTPException(404) if not found or not visible
        """
        obj_id = self._parse_id(session_id, "session_id")
        roles = current_user.roles or []

        # Build visibility query
        visibility_query = self._get_visible_session_query(current_user)

        # Combine with session_id filter
        query = {"_id": obj_id, **visibility_query}

        logger.info(
            f"[get_session] user={current_user.email}, roles={roles}, "
            f"session_id={session_id}, query={query}"
        )

        session = self.sessions_col.find_one(query)
        if not session:
            logger.info("  → Session not found or not visible to user")
            raise HTTPException(status_code=404, detail="Session not found")

        logger.info("  → Session found and visible")
        return SessionDisplay(**self._serialize_doc(session, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

    def get_all_sessions(
        self, current_user, group_id: str | None = None, status: str | None = None
    ) -> list[SessionDisplay]:
        """
        Get sessions with role-based visibility and optional filtering.

        PHASE 1-SCOPING: Visibility rules applied based on user role:
        - SuperAdmin: sees all sessions (org/formateur filters ignored)
        - Admin: sees only sessions in their organization_id
        - Formateur: sees only sessions where formateur_id == current_user.id
        - Formé: sees only sessions where user is in group.membres

        Query params:
        - group_id: Additional filter (respects visibility rules)
        - status: Additional filter (respects visibility rules)

        Args:
            current_user: UserDisplay object (includes roles, id, organism_id)
            group_id: Optional filter by group_id
            status: Optional filter by status ("En cours" or "Terminé")

        Returns:
            List of SessionDisplay objects (filtered by visibility + optional params)
        """
        roles = current_user.roles or []

        logger.info(
            f"[get_all_sessions] user={current_user.email}, roles={roles}, "
            f"group_id={group_id}, status={status}"
        )

        # Start with visibility-based query
        query = self._get_visible_session_query(current_user)

        # Apply optional filters
        if group_id:
            query["group_id"] = group_id
        if status:
            query["status"] = status

        logger.debug(f"  → Final query: {query}")

        sessions = list(self.sessions_col.find(query))
        logger.info(f"  → Returned {len(sessions)} sessions")

        result = []
        for s in sessions:
            result.append(SessionDisplay(**self._serialize_doc(s, extra_id_fields=["group_id", "organization_id", "formateur_id"])))
        return result

    def update_session(self, session_id: str, update_data: SessionUpdate, current_user=None) -> SessionDisplay:
        """
        Update session fields (immutable fields: session_name, group_id, formateur_name, organization_id).

        Updates: description, start_time, end_time, status

        ORG-SCOPING ENFORCEMENT:
        - SuperAdmin: can update any session
        - Admin: can update only sessions where organization_id == current_user.organism_id (403 if mismatch)
        - Formateur: can update only sessions where formateur_id == current_user.id (403 if mismatch)

        TRANSACTION: Wrapped for atomicity with fallback

        Args:
            session_id: Session MongoDB ID
            update_data: SessionUpdate model with optional fields
            current_user: Optional UserDisplay for RBAC enforcement

        Returns:
            Updated SessionDisplay
        """
        logger.info(f"Updating session: {session_id}")

        obj_id = self._parse_id(session_id, "session_id")

        # Fetch the session first (for org-scoping check)
        session = self.sessions_col.find_one({"_id": obj_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # ORG-SCOPING CHECK (NEW)
        if current_user:
            roles = set(current_user.roles or [])

            if "SuperAdmin" not in roles:
                if "Admin" in roles:
                    # Admin can only update own-org sessions
                    if session.get("organization_id") != str(current_user.organism_id):
                        logger.warning(
                            f"[update_session] Access denied: Admin {current_user.email} "
                            f"cannot update session from org {session.get('organization_id')}"
                        )
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Admin can only update sessions in their own organization"
                        )

                elif "Formateur" in roles and session.get("formateur_id") != str(current_user.id):
                    # Formateur can only update own sessions
                    logger.warning(
                        f"[update_session] Access denied: Formateur {current_user.email} "
                        f"cannot update session by {session.get('formateur_id')}"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Formateur can only update their own sessions"
                    )

        # Build update dict with only provided fields
        update_dict = {}
        if update_data.description is not None:
            update_dict["description"] = update_data.description
        if update_data.start_time is not None:
            update_dict["start_time"] = update_data.start_time
        if update_data.end_time is not None:
            update_dict["end_time"] = update_data.end_time
        if update_data.status is not None:
            update_dict["status"] = update_data.status

        if not update_dict:
            # No fields to update
            session = self.sessions_col.find_one({"_id": obj_id})
            if not session:
                raise HTTPException(status_code=404, detail="Session not found")
            return SessionDisplay(**self._serialize_doc(session, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

        update_dict["updated_at"] = datetime.now(timezone.utc)

        def _update_session_logic(session_obj=None):
            """Inner function that can execute with or without transaction."""
            result = self.sessions_col.find_one_and_update(
                {"_id": obj_id},
                {"$set": update_dict},
                return_document=True,
                session=session_obj
            )

            if not result:
                raise HTTPException(status_code=404, detail="Session not found")

            logger.info(f"Session updated: {session_id}")
            return SessionDisplay(**self._serialize_doc(result, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

        try:
            # Try with transaction first
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _update_session_logic(session_obj)
        except Exception as tx_error:
            # INTENTIONAL: Broad exception catch for transaction fallback pattern
            # If transaction fails (e.g., no replica set), retry without transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Transaction failed, retrying without transaction: {tx_error}")
                return _update_session_logic()
            raise

    def delete_session(self, session_id: str, current_user=None) -> dict:
        """
        Delete session by ID.

        ORG-SCOPING ENFORCEMENT:
        - SuperAdmin: can delete any session
        - Admin: can delete only sessions where organization_id == current_user.organism_id
        - Formateur: can delete only sessions where formateur_id == current_user.id

        Transaction: Wrapped for atomicity

        Args:
            session_id: Session MongoDB ID
            current_user: Optional UserDisplay for RBAC enforcement

        Returns:
            Confirmation dict
        """
        logger.info(f"Deleting session: {session_id}")

        obj_id = self._parse_id(session_id, "session_id")

        # Fetch the session first (for org-scoping check)
        session = self.sessions_col.find_one({"_id": obj_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # ORG-SCOPING CHECK (NEW)
        if current_user:
            roles = set(current_user.roles or [])

            if "SuperAdmin" not in roles:
                if "Admin" in roles:
                    # Admin can only delete own-org sessions
                    if session.get("organization_id") != str(current_user.organism_id):
                        logger.warning(
                            f"[delete_session] Access denied: Admin {current_user.email} "
                            f"cannot delete session from org {session.get('organization_id')}"
                        )
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Admin can only delete sessions in their own organization"
                        )

                elif "Formateur" in roles and session.get("formateur_id") != str(current_user.id):
                    # Formateur can only delete own sessions
                    logger.warning(
                        f"[delete_session] Access denied: Formateur {current_user.email} "
                        f"cannot delete session by {session.get('formateur_id')}"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Formateur can only delete their own sessions"
                    )

        def _delete_session_logic(session_obj=None):
            """Inner function that can execute with or without transaction."""
            result = self.sessions_col.delete_one({"_id": obj_id}, session=session_obj)

            if result.deleted_count == 0:
                raise HTTPException(status_code=404, detail="Session not found")

            logger.info(f"Session deleted: {session_id}")
            return {"message": f"Session {session_id} deleted successfully"}

        try:
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _delete_session_logic(session_obj)

        except HTTPException:
            raise
        except Exception as tx_error:
            # If transaction fails (e.g., no replica set), retry without transaction.
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Transaction failed, retrying without transaction: {tx_error}")
                return _delete_session_logic()
            if isinstance(tx_error, PyMongoError):
                logger.exception(f"Error deleting session {session_id}")
                raise HTTPException(status_code=500, detail=f"Failed to delete session: {tx_error!s}")
            raise

    def mark_session_complete(self, session_id: str) -> SessionDisplay:
        """
        Mark session as complete (status = "Terminé").

        Idempotence: If already terminated, returns same session.

        Transaction: Wrapped for atomicity

        Args:
            session_id: Session MongoDB ID

        Returns:
            Updated SessionDisplay
        """
        logger.info(f"Marking session complete: {session_id}")

        obj_id = self._parse_id(session_id, "session_id")

        try:
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                result = self.sessions_col.find_one_and_update(
                    {"_id": obj_id},
                    {
                        "$set": {
                            "status": "Terminé",
                            "updated_at": datetime.now(timezone.utc),
                        }
                    },
                    return_document=True,
                    session=session_obj
                )

                if not result:
                    raise HTTPException(status_code=404, detail="Session not found")

                logger.info(f"Session marked complete: {session_id}")
                return SessionDisplay(**self._serialize_doc(result, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Error marking session complete {session_id}")
            raise HTTPException(status_code=500, detail=f"Failed to mark session complete: {e!s}")
