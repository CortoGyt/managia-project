import os
from datetime import timedelta

from app.auth.oauth2 import create_session_token
from app.core.exceptions import ResourceNotFoundException
from app.core.logger import get_logger
from app.crud.users_crud import UserCRUD
from app.models.users_model import (
    UserCreate,
    UserDisplay,
    UserDisplayEnhanced,
    UserUpdate,
)
from app.services.base import ServiceBase
from app.services.mailer import DryRunMailer
from app.services.organisme_service import OrganismeService
from app.utils.id_utils import to_object_id
from fastapi import HTTPException
from pydantic import ValidationError

logger = get_logger(__name__)

# Role hierarchy: higher index = higher priority
ROLE_HIERARCHY = {
    "Formé": 0,
    "Formateur": 1,
    "Admin": 2,
    "SuperAdmin": 3
}

# Role normalization map (DB values → canonical display values)
ROLE_NORMALIZATION = {
    "superadmin": "SuperAdmin",
    "admin": "Admin",
    "formateur": "Formateur",
    "formé": "Formé",
    "banni": "Banni"
}


class UserService(ServiceBase):
    """User management service.

    REFACTORED: Now extends ServiceBase for consistent MongoDB access.
    """
    def __init__(self):
        super().__init__()
        self.crud = UserCRUD()
        self.organisme_service = OrganismeService()
        # Choose provider: SES when AWS creds present, otherwise DryRunMailer
        if os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY") and os.getenv("AWS_REGION"):
            try:
                # Lazy import to avoid boto3 in non-mailing environments
                from app.services.mailer.ses import SESMailer

                self.mailer = SESMailer()
            except (ImportError, AttributeError, ModuleNotFoundError):
                self.mailer = DryRunMailer()
        else:
            self.mailer = DryRunMailer()
        self.frontend_base = os.getenv("FRONTEND_BASE_URL", "http://16.192.3.43")

    # --- Private helpers ---

    def _format_user(self, user: dict) -> UserDisplay | None:
        """Convert raw MongoDB doc to UserDisplay (ObjectId → str, role normalization)."""
        if not user:
            return None

        # Serialize ObjectIDs to strings (handles _id, organism_id, and group_id)
        user_copy = self._serialize_doc(user, extra_id_fields=["group_id"])

        # Skip incomplete documents
        if not user_copy.get("email") or not user_copy.get("hashed_password"):
            logger.warning(f"Skipping incomplete user doc: {user_copy.get('_id', 'unknown')}")
            return None

        # Normalize roles
        if user_copy.get("roles"):
            user_copy["roles"] = [
                ROLE_NORMALIZATION.get(r.lower(), r) if isinstance(r, str) else r
                for r in user_copy["roles"]
            ]

        try:
            return UserDisplay(**user_copy)
        except (ValueError, TypeError, ValidationError) as e:
            logger.warning(f"Failed to build UserDisplay: {e}")
            return None

    def _format_many(self, users: list) -> list[UserDisplay]:
        """Format a list of raw MongoDB docs, dropping any that fail."""
        result = []
        for user in users:
            formatted = self._format_user(user)
            if formatted:
                result.append(formatted)
        return result

    def _get_user_or_none(self, email: str) -> dict | None:
        """Return user dict or None (never raises)."""
        try:
            return self.crud.get_user_by_email(email)
        except ResourceNotFoundException:
            return None

    # --- Role hierarchy ---

    def check_role_hierarchy(self, current_roles: list[str], target_roles: list[str]):
        """
        Raise 403 if current user's max role is lower than target user's max role.

        - SuperAdmin (3): manage any role
        - Admin (2):      manage Admin (2), Formateur (1), Formé (0)
        - Formateur (1):  manage Formateur (1), Formé (0)
        - Formé (0):      cannot manage anyone
        """
        current_max = -1
        for r in current_roles:
            value = ROLE_HIERARCHY.get(r, -1)
            current_max = max(current_max, value)
        target_max = -1
        for r in target_roles:
            value = ROLE_HIERARCHY.get(r, -1)
            target_max = max(target_max, value)
        if current_max < target_max:
            raise HTTPException(
                status_code=403,
                detail=f"Not authorized to manage users with role(s): {target_roles}"
            )

    # --- Read operations ---

    def get_all_users(self) -> list[UserDisplay]:
        users = self.crud.get_all_users()
        return self._format_many(users)

    def get_user_by_email(self, email: str) -> UserDisplay:
        user = self.crud.get_user_by_email(email)
        return self._format_user(user)

    def get_accessible_users(self, current_user_email: str) -> list[UserDisplay]:
        """
        Return users visible to the current user based on their role:
        - SuperAdmin  → all users
        - Admin       → users in same organism (no SuperAdmin)
        - Formateur   → users in same group (no SuperAdmin, no Admin)
        - Formé       → only themselves
        """
        current_user_obj = self.crud.get_user_by_email(current_user_email)
        if not current_user_obj:
            raise HTTPException(status_code=404, detail="Current user not found in database")

        roles = current_user_obj.get("roles", [])
        logger.info(f"[UserService] get_accessible_users for {current_user_email}, roles={roles}")

        all_users = self.crud.get_all_users()

        if "SuperAdmin" in roles:
            return self._format_many(all_users)

        if "Admin" in roles:
            org = current_user_obj.get("organism_id")
            if not org:
                raise HTTPException(status_code=400, detail="Current user has no organization")
            filtered = []
            for u in all_users:
                same_org = u.get("organism_id") == org
                not_superadmin = "SuperAdmin" not in u.get("roles", [])
                if same_org and not_superadmin:
                    filtered.append(u)
            return self._format_many(filtered)

        if "Formateur" in roles:
            formateur_id = str(current_user_obj.get("_id", ""))
            group_col = self.get_collection("group_db")
            formateur_group = group_col.find_one({"membres": {"$in": [formateur_id]}})
            if not formateur_group:
                raise HTTPException(status_code=400, detail="Current user has no group assigned")
            member_ids = set(formateur_group.get("membres", []))
            filtered = []
            for u in all_users:
                in_group = str(u.get("_id", "")) in member_ids
                not_superadmin = "SuperAdmin" not in u.get("roles", [])
                not_admin = "Admin" not in u.get("roles", [])
                if in_group and not_superadmin and not_admin:
                    filtered.append(u)
            return self._format_many(filtered)

        if "Formé" in roles:
            return self._format_many([current_user_obj])

        raise HTTPException(status_code=403, detail="Not authorized to view users")

    def get_accessible_users_enhanced(self, current_user_email: str) -> list['UserDisplayEnhanced']:
        """
        Return accessible users with enhanced details: organization name and group names.
        Used for user management pages requiring richer context.

        OPTIMIZED: Uses batch query for organisations (single find() instead of N find_one())
        """

        # Get base accessible users
        accessible_users = self.get_accessible_users(current_user_email)

        # Collections for lookups
        organismes_col = self.get_collection("organismes_db")
        group_col = self.get_collection("group_db")

        # Batch orgs: fetch ALL unique org_ids in ONE query (instead of N find_one())
        org_ids = {u.organism_id for u in accessible_users if u.organism_id}
        org_map = {}
        if org_ids:
            orgs = organismes_col.find({"_id": {"$in": [to_object_id(oid) for oid in org_ids]}})
            org_map = {str(o["_id"]): o.get("nom", "Unknown") for o in orgs}

        # Build map: user_id → group_names
        user_groups_map = {}  # user_id (string) → [group_names]
        for group in group_col.find({}):
            group_name = group.get("nom_identifiant", group.get("name", "Unknown"))
            for member_id in group.get("membres", []):
                user_groups_map.setdefault(str(member_id), []).append(group_name)

        # Enhance each user with org name and group names (O(1) lookups)
        enhanced = []
        for user in accessible_users:
            # Get group names for this user
            group_names = user_groups_map.get(str(user.id), [])

            # Create enhanced user with org_name from batch map (no DB hit)
            enhanced_user = UserDisplayEnhanced(
                **user.model_dump(by_alias=False),
                organism_name=org_map.get(str(user.organism_id)) if user.organism_id else None,
                group_names=group_names
            )
            enhanced.append(enhanced_user)

        logger.debug(f"get_accessible_users_enhanced: Returned {len(enhanced)} users with organization and group details")
        return enhanced

    def get_current_user_enhanced(self, user_email: str) -> UserDisplayEnhanced:
        """
        Récupère un utilisateur unique enrichi avec organism_name et group_names.
        Utilisé par GET /users/me pour fournir un contexte riche sans faire de scan complet.

        Optimisation : Requêtes minimales
        - 1 × find_one() sur users_db (via _get_user_or_none)
        - 1 × find_one() sur organismes_db (pour org_name)
        - 1 × find() filtrée sur group_db (seulement les groupes contenant cet utilisateur)
        """
        # Récupère l'utilisateur brut (dict MongoDB sérialisé)
        raw_user = self._get_user_or_none(user_email)
        if not raw_user:
            raise ResourceNotFoundException(
                "User",
                log_details=f"User not found by email: {user_email}"
            )

        # Convertit en UserDisplay normalisé (ObjectId → str, rôles normalisés)
        user_display = self._format_user(raw_user)
        if not user_display:
            raise ResourceNotFoundException(
                "User",
                log_details=f"Failed to format user: {user_email}"
            )

        # Collections pour enrichissement
        organismes_col = self.get_collection("organismes_db")
        group_col = self.get_collection("group_db")

        # Récupère le nom de l'organisation (si définie)
        org_name = None
        if user_display.organism_id:
            org = organismes_col.find_one({"_id": to_object_id(user_display.organism_id)})
            if org:
                org_name = org.get("nom", "Unknown Organization")

        # Récupère les noms des groupes contenant cet utilisateur
        # Filtre direct sur le tableau members plutôt que scan complet
        group_names = []
        user_id_str = str(user_display.id)
        for group in group_col.find({"membres": user_id_str}):
            group_name = group.get("nom_identifiant", group.get("name", "Unknown"))
            group_names.append(group_name)

        logger.debug(f"[get_current_user_enhanced] User {user_email}: org_name={org_name}, group_count={len(group_names)}")

        # Construit l'utilisateur enrichi
        enhanced_user = UserDisplayEnhanced(
            **user_display.model_dump(by_alias=False),
            organism_name=org_name,
            group_names=group_names
        )

        return enhanced_user

    def get_formaturs_by_organism(self, current_user: 'UserDisplay', organism_id: str | None = None) -> list[UserDisplay]:
        """
        Get all users with Formateur role, optionally filtered by organism_id.

        Access control:
        - SuperAdmin: can fetch from any organization (or all if no organism_id specified)
        - Admin: can fetch from their own organization (organism_id param ignored)
        - Formateur: can fetch from their own organization (organism_id param ignored)

        Returns: List of UserDisplay objects with Formateur role
        """

        roles = current_user.roles or []
        current_org = current_user.organism_id

        logger.info(f"[get_formaturs_by_organism] current_user: {current_user.email}, roles: {roles}, requested_org: {organism_id}")

        # Determine which organization to filter by
        if "SuperAdmin" in roles:
            # SuperAdmin can access any org, or all if no org specified
            target_org = organism_id
            logger.debug(f"  SuperAdmin access: target_org = {target_org}")
        elif "Admin" in roles or "Formateur" in roles:
            # Admin and Formateur can only access their own org
            target_org = current_org
            if organism_id and organism_id != current_org:
                logger.warning(f"  {roles[0]} {current_user.email} attempted to access different org {organism_id}, using their own {current_org}")
            logger.debug(f"  {roles[0]} access: target_org = {target_org}")
        else:
            raise HTTPException(status_code=403, detail="Not authorized to fetch formaturs")

        # Fetch all users
        all_users = self.crud.get_all_users()

        # Filter: has Formateur role, matches target_org (if specified)
        filtered = []
        for user in all_users:
            has_formateur_role = "Formateur" in user.get("roles", [])
            if not has_formateur_role:
                continue

            # If target_org specified, must match it
            if target_org:
                user_org = user.get("organism_id")
                if user_org != target_org:
                    continue

            formatted_user = self._format_user(user)
            if formatted_user:
                filtered.append(formatted_user)

        logger.info(f"  → Returned {len(filtered)} formaturs")
        return filtered

    # --- Write operations ---

    def create_user(self, user_data: UserCreate) -> UserDisplay:
        new_user = self.crud.create_user(user_data)
        return self._format_user(new_user)

    def update_user(self, email: str, user_data: UserUpdate) -> UserDisplay:
        updated = self.crud.update_user(email, user_data)
        return self._format_user(updated)

    def delete_user(self, user_id: str) -> bool:
        return self.crud.delete_user(user_id)

    def set_user_active(self, email: str):
        self.crud.set_user_active(email)

    def set_user_inactive(self, email: str):
        self.crud.set_user_inactive(email)

    # --- Managed operations (with permission checks) ---

    def _check_management_permission(self, current_user_obj: dict, target: dict, action: str = "manage") -> None:
        """
        Raise 403 if current user cannot perform action on target user.
        Performs type-safe comparisons: normalizes both sides to strings before comparing IDs.
        target may have: organism_id (ObjectId or string), group_id (ObjectId or string), roles.
        current_user_obj has: organism_id, group_id, roles (already serialized to strings).
        """
        target_roles = target.get("roles", ["Formé"])
        if "SuperAdmin" in target_roles and "SuperAdmin" not in current_user_obj.get("roles", []):
            raise HTTPException(status_code=403, detail=f"Not authorized to {action} SuperAdmin users")

        if "SuperAdmin" in current_user_obj.get("roles", []):
            return

        if "Admin" in current_user_obj.get("roles", []):
            # Normalize both sides to strings for safe comparison (target may have ObjectId or string)
            target_org = str(target.get("organism_id")) if target.get("organism_id") else None
            current_org = str(current_user_obj.get("organism_id")) if current_user_obj.get("organism_id") else None
            if target_org != current_org:
                raise HTTPException(status_code=403, detail=f"Can only {action} users in your organization")
            return

        if "Formateur" in current_user_obj.get("roles", []):
            # Normalize both sides to strings for safe comparison (target may have ObjectId or string)
            target_group = str(target.get("group_id")) if target.get("group_id") else None
            current_group = str(current_user_obj.get("group_id")) if current_user_obj.get("group_id") else None
            if target_group != current_group:
                raise HTTPException(status_code=403, detail=f"Can only {action} users in your group")
            return

        raise HTTPException(status_code=403, detail=f"Not authorized to {action} users")

    def _send_password_reset_email(self, email: str) -> None:
        """Send a password setup/reset email via configured mailer. Logs warning on failure, does not raise."""

        try:
            session_token = create_session_token(
                email=email,
                session_name="password_reset",
                expires_delta=timedelta(days=1),
            )
            frontend = self.frontend_base.rstrip("/")
            reset_link = f"{frontend}/sign-up?session_token={session_token}"

            html = f"""
            <html>
              <body>
                <p>Bonjour,</p>
                <p>Cliquez ici pour configurer votre mot de passe: <a href=\"{reset_link}\">Configurer mon mot de passe</a></p>
                <p>Si vous n'avez pas demandé cette action, ignorez ce message.</p>
              </body>
            </html>
            """

            resp = self.mailer.send_email(to=email, subject="Configurer votre mot de passe - Bienvenue", html=html)
            logger.info(f"[UserService] Password reset email sent to {email}, resp={resp}")
        except (RuntimeError, OSError, TypeError, ValueError) as e:
            logger.error(f"[UserService] Failed to send password reset email to {email}: {e}")

    def managed_create_user(self, current_user_email: str, user_data: UserCreate) -> UserDisplay:
        from app.crud.organismes_crud import OrganismeCRUD

        current_user_obj = self.crud.get_user_by_email(current_user_email)
        if not current_user_obj:
            raise HTTPException(status_code=404, detail="Current user not found")

        # Convert string IDs from API to ObjectId for internal consistency
        organism_id_obj = to_object_id(user_data.organism_id) if user_data.organism_id else None
        group_id = getattr(user_data, "group_id", None)

        target_roles = user_data.roles if user_data.roles else ["Formé"]
        if "SuperAdmin" in target_roles and "SuperAdmin" not in current_user_obj.get("roles", []):
            raise HTTPException(status_code=403, detail="Not authorized to create SuperAdmin users")

        # SuperAdmin users don't require organization assignment
        if "SuperAdmin" in target_roles:
            user_data.organism_id = None
            organism_id_obj = None
        elif not organism_id_obj:
            # If no organization provided, use current user's organization (if they have one)
            if "SuperAdmin" in current_user_obj.get("roles", []):
                # SuperAdmin creating non-SuperAdmin: org_id is optional
                user_data.organism_id = None
            else:
                # Admin/Formateur creating user: must have org_id
                current_org = current_user_obj.get("organism_id")
                if not current_org:
                    raise HTTPException(status_code=400, detail="Organization is required for this role")
                organism_id_obj = to_object_id(current_org)
                user_data.organism_id = str(organism_id_obj)
        else:
            # VALIDATE: Ensure the organization actually exists in the database
            org_crud = OrganismeCRUD()
            org = org_crud.get_organisme(str(organism_id_obj))
            if not org:
                raise HTTPException(
                    status_code=400,
                    detail=f"Organization '{organism_id_obj}' does not exist. Cannot create user with invalid organization."
                )

        self._check_management_permission(
            current_user_obj,
            {"organism_id": organism_id_obj, "group_id": group_id, "roles": target_roles},
            "create",
        )
        self.check_role_hierarchy(current_user_obj.get("roles", []), target_roles)

        if self._get_user_or_none(user_data.email):
            raise HTTPException(status_code=400, detail="User already exists")

        new_user = self.crud.create_user(user_data)
        if not user_data.password:
            self._send_password_reset_email(user_data.email)
        return self._format_user(new_user)

    def managed_update_user(self, current_user_email: str, user_email: str, user_data: UserUpdate) -> UserDisplay:
        current_user_obj = self.crud.get_user_by_email(current_user_email)
        target_user = self._get_user_or_none(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="User not found")
        self._check_management_permission(current_user_obj, target_user, "update")
        self.check_role_hierarchy(current_user_obj.get("roles", []), target_user.get("roles", ["Formé"]))

        # Synchronize admin_ids in organisme if Admin/SuperAdmin role is removed
        # (organism_id is immutable on UserUpdate, so reassignment between orgs
        # isn't possible through this method)
        was_admin = "Admin" in target_user.get("roles", []) or "SuperAdmin" in target_user.get("roles", [])

        new_roles = user_data.roles if user_data.roles is not None else target_user.get("roles", [])
        will_be_admin = "Admin" in new_roles or "SuperAdmin" in new_roles

        try:
            if was_admin and not will_be_admin:
                # Remove from old org if was admin (will raise ValueError if last admin)
                self.organisme_service.remove_admin_from_org(
                    str(target_user.get("organism_id")), str(target_user["_id"])
                )
                logger.info(f"Admin {target_user['_id']} removed from org during role change")
        except ValueError as e:
            # Last admin protection or validation error → return 409 Conflict
            logger.warning(f"Admin sync failed during update of {user_email}: {e}")
            raise HTTPException(status_code=409, detail=f"Cannot update user: {e!s}")

        return self.update_user(user_email, user_data)

    def managed_set_user_inactive(self, current_user_email: str, email: str) -> dict:
        current_user_obj = self.crud.get_user_by_email(current_user_email)
        target_user = self._get_user_or_none(email)
        if not target_user:
            raise HTTPException(status_code=404, detail="User not found")
        if email == current_user_email:
            raise HTTPException(status_code=400, detail="Cannot deactivate your own account")
        self._check_management_permission(current_user_obj, target_user, "deactivate")
        self.check_role_hierarchy(current_user_obj.get("roles", []), target_user.get("roles", ["Formé"]))
        self.set_user_inactive(email)
        return {"message": "User set as inactive"}

    def managed_delete_user(self, current_user_email: str, user_email: str) -> dict:
        current_user_obj = self.crud.get_user_by_email(current_user_email)
        target_user = self._get_user_or_none(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="User not found")
        if user_email == current_user_email:
            raise HTTPException(status_code=400, detail="Cannot delete your own account")
        self._check_management_permission(current_user_obj, target_user, "delete")
        self.check_role_hierarchy(current_user_obj.get("roles", []), target_user.get("roles", ["Formé"]))

        # Synchronize admin_ids in organisme before deletion
        was_admin = "Admin" in target_user.get("roles", []) or "SuperAdmin" in target_user.get("roles", [])
        if was_admin:
            org_id = target_user.get("organism_id")
            user_id = str(target_user.get("_id"))
            try:
                # Will raise ValueError if this is the last admin (prevents orphaning org)
                self.organisme_service.remove_admin_from_org(str(org_id), user_id)
                logger.info(f"Admin {user_id} removed from org {org_id} before deletion")
            except ValueError as e:
                # Last admin protection → return 409 Conflict
                logger.warning(f"Cannot delete admin user {user_email}: {e}")
                raise HTTPException(status_code=409, detail=f"Cannot delete user: {e!s}")

        success = self.delete_user(str(target_user.get("_id")))
        if not success:
            raise HTTPException(status_code=400, detail="Failed to delete user")
        return {"success": True, "message": f"User {user_email} deleted successfully"}

    def managed_get_user(self, current_user_email: str, user_email: str) -> UserDisplay:
        current_user_obj = self.crud.get_user_by_email(current_user_email)
        target_user = self._get_user_or_none(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="User not found")
        if "SuperAdmin" not in current_user_obj.get("roles", []):
            if "Admin" in current_user_obj.get("roles", []):
                if target_user.get("organism_id") != current_user_obj.get("organism_id"):
                    raise HTTPException(status_code=403, detail="Access denied")
            elif "Formateur" in current_user_obj.get("roles", []):
                if target_user.get("group_id") != current_user_obj.get("group_id"):
                    raise HTTPException(status_code=403, detail="Access denied")
            elif user_email != current_user_email:
                raise HTTPException(status_code=403, detail="Access denied")
        return self._format_user(target_user)

    def managed_send_password_reset(self, current_user_email: str, user_email: str) -> dict:
        current_user_obj = self.crud.get_user_by_email(current_user_email)
        target_user = self._get_user_or_none(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="User not found")
        self._check_management_permission(current_user_obj, target_user, "send password reset to")
        # Allow dry-run mailer when provider not configured; it will persist the
        # outgoing email and return a diagnostic response.

        session_token = create_session_token(
            email=user_email,
            session_name="password_reset",
            expires_delta=timedelta(days=1),
        )
        frontend = self.frontend_base.rstrip("/")
        reset_link = f"{frontend}/sign-up?session_token={session_token}"

        html = f"""
        <html>
          <body>
            <p>Bonjour,</p>
            <p>Cliquez ici pour réinitialiser votre mot de passe: <a href=\"{reset_link}\">Réinitialiser mon mot de passe</a></p>
            <p>Si vous n'avez pas demandé cette action, ignorez ce message.</p>
          </body>
        </html>
        """

        try:
            self.mailer.send_email(to=user_email, subject="Réinitialiser votre mot de passe", html=html)
        except (RuntimeError, OSError, TypeError, ValueError) as e:
            logger.error(f"[UserService] Mail send request error for {user_email}: {e}")
            raise HTTPException(status_code=500, detail="Failed to send email")

        logger.info(f"[UserService] Password reset email sent to {user_email}")
        return {"success": True, "message": f"Password reset email sent to {user_email}"}
