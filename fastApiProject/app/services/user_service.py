from typing import List, Optional
from bson import ObjectId
from fastapi import HTTPException

from app.crud.users_crud import UserCRUD
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from app.core.logger import get_logger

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


class UserService:
    def __init__(self):
        self.crud = UserCRUD()

    # --- Private helpers ---

    def _format_user(self, user: dict) -> Optional[UserDisplay]:
        """Convert raw MongoDB doc to UserDisplay (ObjectId → str, role normalization)."""
        if not user:
            return None

        user_copy = user.copy() if isinstance(user, dict) else dict(user)

        # Skip incomplete documents
        if not user_copy.get("email") or not user_copy.get("hashed_password"):
            logger.warning(f"Skipping incomplete user doc: {user_copy.get('_id', 'unknown')}")
            return None

        # _id → str
        if "_id" in user_copy and user_copy["_id"]:
            user_copy["_id"] = str(user_copy["_id"])
        if "organism_id" in user_copy and user_copy["organism_id"]:
            if isinstance(user_copy["organism_id"], ObjectId):
                user_copy["organism_id"] = str(user_copy["organism_id"])
        if "group_id" in user_copy and user_copy["group_id"]:
            if isinstance(user_copy["group_id"], ObjectId):
                user_copy["group_id"] = str(user_copy["group_id"])

        # Normalize roles
        if "roles" in user_copy and user_copy["roles"]:
            user_copy["roles"] = [
                ROLE_NORMALIZATION.get(r.lower(), r) if isinstance(r, str) else r
                for r in user_copy["roles"]
            ]

        try:
            return UserDisplay(**user_copy)
        except Exception as e:
            logger.warning(f"Failed to build UserDisplay: {e}")
            return None

    def _format_many(self, users: list) -> List[UserDisplay]:
        """Format a list of raw MongoDB docs, dropping any that fail."""
        result = []
        for user in users:
            formatted = self._format_user(user)
            if formatted:
                result.append(formatted)
        return result

    # --- Role hierarchy ---

    def check_role_hierarchy(self, current_roles: List[str], target_roles: List[str]):
        """
        Raise 403 if current user's max role is lower than target user's max role.

        - SuperAdmin (3): manage any role
        - Admin (2):      manage Admin (2), Formateur (1), Formé (0)
        - Formateur (1):  manage Formateur (1), Formé (0)
        - Formé (0):      cannot manage anyone
        """
        current_max = max((ROLE_HIERARCHY.get(r, -1) for r in current_roles), default=-1)
        target_max = max((ROLE_HIERARCHY.get(r, -1) for r in target_roles), default=-1)
        if current_max < target_max:
            raise HTTPException(
                status_code=403,
                detail=f"Not authorized to manage users with role(s): {target_roles}"
            )

    # --- Read operations ---

    def get_all_users(self) -> List[UserDisplay]:
        users = self.crud.get_all_users()
        return self._format_many(users)

    def get_user_by_email(self, email: str) -> UserDisplay:
        user = self.crud.get_user_by_email(email)
        return self._format_user(user)

    def get_accessible_users(self, current_user_email: str) -> List[UserDisplay]:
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
            group = current_user_obj.get("group_id")
            if not group:
                raise HTTPException(status_code=400, detail="Current user has no group assigned")
            filtered = []
            for u in all_users:
                same_group = u.get("group_id") == group
                not_superadmin = "SuperAdmin" not in u.get("roles", [])
                not_admin = "Admin" not in u.get("roles", [])
                if same_group and not_superadmin and not_admin:
                    filtered.append(u)
            return self._format_many(filtered)

        if "Formé" in roles:
            return self._format_many([current_user_obj])

        raise HTTPException(status_code=403, detail="Not authorized to view users")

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
