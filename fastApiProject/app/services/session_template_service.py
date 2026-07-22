from typing import List, Optional
from datetime import datetime, timedelta

from app.models.session_template_model import (
    SessionTemplateCreate,
    SessionTemplateDisplay,
    SessionTemplateUpdate,
    CloneSessionTemplateRequest,
)
from app.models.session_model import SessionCreate, SessionDisplay
from app.crud.session_templates_crud import SessionTemplateCRUD
from app.services.session_service import SessionService
from app.core.logger import get_logger
from app.core.exceptions import ValidationException
from fastapi import HTTPException, status

logger = get_logger(__name__)


class SessionTemplateService:
    """
    Service layer for SessionTemplate with org-scoping and access control.

    ORG-SCOPING:
    - SuperAdmin: can access/modify templates from any org
    - Admin/Formateur: can only access/modify templates from their own org
    - Organization_id is IMMUTABLE after template creation
    """

    def __init__(self):
        self.crud = SessionTemplateCRUD()
        self.session_service = SessionService()

    def _get_visible_templates_query(self, current_user, requested_org_id: str = None) -> dict:
        """
        Build MongoDB query for visible templates based on user role.

        With nullable organization_id:
        - null = global template (visible to all)
        - "org123" = private to that org

        Access control:
        - SuperAdmin: can see all templates (global + any org)
        - Admin/Formateur: can see global + their org's private templates

        Args:
            current_user: UserDisplay with roles and organism_id
            requested_org_id: Optional org ID to filter by (ignored for non-SuperAdmin)

        Returns:
            dict: MongoDB query

        Raises:
            HTTPException 403 if not authorized
        """
        roles = current_user.roles or []
        current_org = current_user.organism_id

        logger.info(
            f"[_get_visible_templates_query] user: {current_user.email}, roles: {roles}, "
            f"current_org: {current_org}, requested_org: {requested_org_id}"
        )

        if "SuperAdmin" not in roles and "Admin" not in roles and "Formateur" not in roles:
            raise HTTPException(status_code=403, detail="Not authorized to access session templates")

        if "SuperAdmin" in roles:
            # SuperAdmin sees all templates
            if requested_org_id:
                # Specific org: global + that org's private
                query = {"$or": [{"organization_id": None}, {"organization_id": requested_org_id}]}
                logger.debug(f"  SuperAdmin filtering by org {requested_org_id}")
            else:
                # All orgs: return all templates (global + all private)
                query = {}
                logger.debug(f"  SuperAdmin seeing all templates")
        else:
            # Admin/Formateur: see global + their org only
            query = {"$or": [{"organization_id": None}, {"organization_id": current_org}]}
            logger.debug(f"  {roles[0]} seeing global + org {current_org}")

        return query

    def create_template(
        self, template_data: SessionTemplateCreate, current_user
    ) -> SessionTemplateDisplay:
        """
        Create a new template with role-based org assignment.

        VALIDATION:
        - User must have SuperAdmin or Admin role
        - SuperAdmin: can set organization_id to null (global) or specific org
        - Admin: organization_id is forced to their own org (cannot create global)

        IMMUTABLE after creation:
        - template_type
        - name
        - organization_id

        Args:
            template_data: SessionTemplateCreate
            current_user: UserDisplay with roles

        Returns:
            SessionTemplateDisplay with created template ID

        Raises:
            HTTPException 403 if user not authorized
            ValidationException if validation fails
        """
        roles = current_user.roles or []
        if "SuperAdmin" not in roles and "Admin" not in roles:
            raise HTTPException(
                status_code=403,
                detail="Only SuperAdmin or Admin can create templates"
            )

        # Enforce org-scoping: Admin cannot create global templates
        if "Admin" in roles and "SuperAdmin" not in roles:
            template_data.organization_id = current_user.organism_id

        logger.info(
            f"Creating template: {template_data.name} for org {template_data.organization_id}"
        )

        # Check for duplicate name within org (null templates are globally unique)
        existing = self.crud.get_all_templates(
            {
                "name": template_data.name,
                "organization_id": template_data.organization_id,
            }
        )
        if existing:
            raise ValidationException(
                message=f"Template with name '{template_data.name}' already exists",
                log_details={
                    "template_name": template_data.name,
                    "organization_id": template_data.organization_id,
                    "error_type": "DuplicateTemplateError",
                }
            )

        # Create template
        template_doc = self.crud.create_template(template_data)
        logger.info(f"Template created: {template_doc.get('_id')}")

        return SessionTemplateDisplay(**template_doc)

    def get_all_templates(
        self, current_user, org_id: str = None
    ) -> List[SessionTemplateDisplay]:
        """
        List all visible templates (global + org-scoped) respecting access control.

        Visibility:
        - SuperAdmin: can see all templates (global + any org's private)
        - Admin/Formateur: can see global + their org's private templates only

        Args:
            current_user: UserDisplay with roles and organism_id
            org_id: Optional org ID to filter by (ignored for non-SuperAdmin)

        Returns:
            List of SessionTemplateDisplay objects

        Raises:
            HTTPException 403 if not authorized
        """
        query = self._get_visible_templates_query(current_user, org_id)

        logger.info(
            f"[get_all_templates] user: {current_user.email}, "
            f"query: {query}"
        )

        # Fetch
        templates = self.crud.get_all_templates(query)
        logger.info(f"  → Returned {len(templates)} templates")

        return [SessionTemplateDisplay(**t) for t in templates]

    def get_template(self, template_id: str, current_user) -> SessionTemplateDisplay:
        """
        Get single template with access control.

        Access control:
        - SuperAdmin: can read any template (global + any org's private)
        - Admin/Formateur: can read global + their org's private templates only

        Args:
            template_id: MongoDB template ID
            current_user: UserDisplay

        Returns:
            SessionTemplateDisplay

        Raises:
            HTTPException 403 if user cannot access this template
            HTTPException 404 if template not found
        """
        template = self.crud.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

        # Check visibility: global templates visible to all, private only to org
        template_org = template.get("organization_id")
        current_org = current_user.organism_id
        roles = current_user.roles or []

        if template_org is None:
            # Global template: everyone can read
            logger.info(f"Retrieved global template: {template_id}")
        elif template_org == current_org or "SuperAdmin" in roles:
            # Org-specific template: only that org or SuperAdmin
            logger.info(f"Retrieved template from org {template_org}: {template_id}")
        else:
            # Different org, not SuperAdmin - return 404 to not leak existence
            raise HTTPException(status_code=404, detail="Template not found")

        return SessionTemplateDisplay(**template)

    def update_template(
        self, template_id: str, template_data: SessionTemplateUpdate, current_user
    ) -> SessionTemplateDisplay:
        """
        Update template (partial update).

        IMMUTABLE FIELDS (cannot be updated):
        - name
        - template_type
        - organization_id

        MUTATION RESTRICTIONS:
        - SuperAdmin: can update any template (global + org-specific)
        - Admin: can update only their org's private templates (NOT global)
        - Formateur: cannot update any template

        Args:
            template_id: MongoDB template ID
            template_data: SessionTemplateUpdate
            current_user: UserDisplay

        Returns:
            Updated SessionTemplateDisplay

        Raises:
            HTTPException 403 if user not authorized to mutate this template
            HTTPException 404 if template not found
        """
        # Get template
        template = self.crud.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

        # Check mutation permissions
        roles = current_user.roles or []
        template_org = template.get("organization_id")
        current_org = current_user.organism_id

        if "SuperAdmin" not in roles and "Admin" not in roles:
            raise HTTPException(status_code=403, detail="Only Admin or SuperAdmin can update templates")

        # Admin cannot mutate global templates (organization_id=None)
        if "Admin" in roles and "SuperAdmin" not in roles and template_org is None:
            raise HTTPException(
                status_code=403,
                detail="Admin cannot modify global templates (SuperAdmin-only)"
            )

        # Admin can only mutate their own org's templates
        if "Admin" in roles and "SuperAdmin" not in roles and template_org != current_org:
            raise HTTPException(status_code=404, detail="Template not found")

        logger.info(f"Updating template: {template_id}")

        # Update
        updated = self.crud.update_template(template_id, template_data)
        if not updated:
            raise HTTPException(status_code=404, detail="Template not found after update")

        logger.info(f"Template updated: {template_id}")
        return SessionTemplateDisplay(**updated)

    def delete_template(self, template_id: str, current_user) -> dict:
        """
        Delete template.

        DELETION RESTRICTIONS:
        - SuperAdmin: can delete any template (global + org-specific)
        - Admin: can delete only their org's private templates (NOT global)
        - Formateur: cannot delete any template

        Args:
            template_id: MongoDB template ID
            current_user: UserDisplay

        Returns:
            dict with message

        Raises:
            HTTPException 403 if user not authorized to delete this template
            HTTPException 404 if template not found
        """
        # Get template
        template = self.crud.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

        # Check deletion permissions
        roles = current_user.roles or []
        template_org = template.get("organization_id")
        current_org = current_user.organism_id

        if "SuperAdmin" not in roles and "Admin" not in roles:
            raise HTTPException(status_code=403, detail="Only Admin or SuperAdmin can delete templates")

        # Admin cannot delete global templates (organization_id=None)
        if "Admin" in roles and "SuperAdmin" not in roles and template_org is None:
            raise HTTPException(
                status_code=403,
                detail="Admin cannot delete global templates (SuperAdmin-only)"
            )

        # Admin can only delete their own org's templates
        if "Admin" in roles and "SuperAdmin" not in roles and template_org != current_org:
            raise HTTPException(status_code=404, detail="Template not found")

        logger.info(f"Deleting template: {template_id}")

        success = self.crud.delete_template(template_id)
        if not success:
            raise HTTPException(status_code=404, detail="Template not found")

        logger.info(f"Template deleted: {template_id}")
        return {"message": f"Template {template_id} deleted"}

    def clone_template_into_session(
        self, template_id: str, clone_request: CloneSessionTemplateRequest, current_user
    ) -> SessionDisplay:
        """
        Clone a SessionTemplate into a real Session instance.

        WORKFLOW:
        1. Fetch template with visibility check (respects org-scoping)
        2. Validate template exists and is visible to user
        3. Derive end_time if not provided (start_time + template.default_duration)
        4. Build SessionCreate payload combining template fields + request fields
        5. Call session_service.create_session() (reuses all its validation)
        6. Store source_template_id for traceability

        ACCESS CONTROL:
        - User can only clone templates they can see (global or their org's private)

        VALIDATION (delegated to create_session):
        - formateur_id must exist and have Formateur role
        - group_id must exist
        - session_name + formateur_id + group_id must be unique
        - end_time > start_time

        Args:
            template_id: MongoDB template ID
            clone_request: CloneSessionTemplateRequest (group_id, formateur_id, start_time, end_time, session_name, description)
            current_user: UserDisplay with roles and organism_id

        Returns:
            SessionDisplay (newly created session)

        Raises:
            HTTPException 404 if template not found or not visible
            HTTPException 403 if not authorized to clone
            HTTPException 400 if clone request invalid (from create_session validation)
        """
        logger.info(
            f"[clone_template_into_session] template_id: {template_id}, "
            f"user: {current_user.email}, group: {clone_request.group_id}, "
            f"formateur: {clone_request.formateur_id}, start_time: {clone_request.start_time}"
        )

        # ROLE CHECK: Only SuperAdmin, Admin, Formateur can clone templates
        allowed_roles = {"SuperAdmin", "Admin", "Formateur"}
        user_roles = set(current_user.roles or [])
        if not user_roles.intersection(allowed_roles):
            logger.warning(
                f"[clone_template_into_session] Access denied for user {current_user.email} with roles {user_roles}. "
                f"Only {allowed_roles} can clone templates."
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: Only SuperAdmin, Admin, and Formateur roles can clone templates.",
            )

        # Step 1: Fetch template with visibility check
        template = self.get_template(template_id, current_user)
        logger.info(f"Template retrieved successfully: {template_id}")

        # Step 2: Derive end_time if not provided
        if clone_request.end_time is None:
            # Add default_duration (in minutes) to start_time
            end_time = clone_request.start_time + timedelta(minutes=template.default_duration)
            logger.info(
                f"Derived end_time from template.default_duration ({template.default_duration}min): {end_time}"
            )
        else:
            end_time = clone_request.end_time

        # Step 3: Determine session_name (use request or template name)
        session_name = clone_request.session_name or template.name
        logger.info(f"Session name: {session_name}")

        # Step 4: Determine description (use request or template description)
        description = clone_request.description if clone_request.description is not None else template.description

        # Step 5: Build SessionCreate payload
        session_create = SessionCreate(
            session_name=session_name,
            description=description,
            start_time=clone_request.start_time,
            end_time=end_time,
            formateur_id=clone_request.formateur_id,
            group_id=clone_request.group_id,
            organization_id=current_user.organism_id,  # Use current user's org
            model_allocation=template.model_allocation,  # Copy from template
            source_template_id=str(template.id),  # Store reference for traceability
            status="En cours",  # Default status for new sessions
        )

        logger.debug(
            f"Built SessionCreate payload: session_name={session_create.session_name}, "
            f"start={session_create.start_time}, end={session_create.end_time}"
        )

        # Step 6: Call create_session WITHOUT current_user parameter
        # INTENTIONAL: We deliberately omit current_user here so that Formateur clones bypass the
        # create_session() RBAC check that normally rejects Formateur direct creation (403).
        # This is the ONLY way Formateur can create sessions - via template cloning.
        # The authorization was already verified in Step 1 (get_template with visibility check),
        # and we explicitly set organization_id=current_user.organism_id above (line 423).
        # Do NOT add current_user parameter here without carefully reviewing the clone flow.
        session = self.session_service.create_session(session_create, formateur_id=str(current_user.id))
        logger.info(f"Session created from template clone: {session.id}")

        return session
