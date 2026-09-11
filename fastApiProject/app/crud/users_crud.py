import datetime

from app.core.error_handler import log_database_error
from app.core.exceptions import (
    DatabaseException,
    DuplicateResourceException,
    ResourceNotFoundException,
)
from app.core.logger import get_logger
from app.core.security import verify_password
from app.crud.base_crud import BaseCRUD
from app.models.users_model import DEFAULT_ROLE, UserCreate, UserInDB, UserUpdate
from app.utils.counter_utils import generate_matricule
from app.utils.id_utils import to_object_id
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = get_logger(__name__)

class UserCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.users_collection

    def create_user(self, user_data: UserCreate):
        """Creates a user with normalized lowercase email and ObjectId for IDs."""
        normalized_email = user_data.email.lower()

        if self.db.find_one({"email": normalized_email}):
            log_database_error("insert", "users_db", error="duplicate_email")
            raise DuplicateResourceException(
                "Email",
                log_details=f"Attempted to create user with existing email: {normalized_email}"
            )

        user_data_dict = user_data.model_dump()
        user_data_dict.pop('password', None)

        # Standardize data
        user_data_dict["email"] = normalized_email
        user_data_dict["hashed_password"] = "PENDING"
        user_data_dict["is_active"] = False
        user_data_dict["created_at"] = datetime.datetime.now(datetime.timezone.utc)

        if "roles" not in user_data_dict or not user_data_dict["roles"]:
            user_data_dict["roles"] = [DEFAULT_ROLE]

        # Convert string IDs to ObjectId for MongoDB storage (Option C)
        if user_data_dict.get("organism_id"):
            user_data_dict["organism_id"] = to_object_id(user_data_dict["organism_id"])
        if user_data_dict.get("group_id"):
            user_data_dict["group_id"] = to_object_id(user_data_dict["group_id"])

        # Generate matricule based on org_code and user initials
        if not user_data_dict.get("organism_id"):
            # SuperAdmin case: no organization (None or empty string)
            org_code = "SYSADMIN"
        else:
            # Fetch organisme to get org_code
            organism_id = user_data_dict["organism_id"]
            organisme_col = self.mongo_access.db["organismes_db"]
            organisme_doc = organisme_col.find_one({"_id": organism_id})

            if not organisme_doc:
                log_database_error("lookup", "organismes_db", error="organisme_not_found")
                raise ResourceNotFoundException(
                    "Organisme",
                    log_details=f"Organisme not found for ID: {organism_id}"
                )

            org_code = organisme_doc.get("org_code")
            if not org_code:
                log_database_error("lookup", "organismes_db", error="org_code_missing")
                raise ValueError(f"Organisme {organism_id} has no org_code")

        # Generate matricule (uses atomic counter for sequence number)
        prenom = user_data_dict.get("prenom", "")
        nom = user_data_dict.get("nom", "")
        matricule = generate_matricule(org_code, prenom, nom)
        user_data_dict["matricule"] = matricule
        logger.info(f"Generated matricule {matricule} for user {normalized_email} at org {org_code}")

        try:
            result = self.db.insert_one(user_data_dict)
            user_data_dict["_id"] = result.inserted_id
            return user_data_dict
        except DuplicateKeyError as e:
            # Catch duplicate matricule (unique index violation on matricule field)
            log_database_error("insert", "users_db", error="duplicate_matricule")
            raise DuplicateResourceException(
                "Matricule",
                log_details=f"Duplicate matricule {matricule} during user creation for email {normalized_email}: {e!s}"
            )
        except PyMongoError as e:
            log_database_error("insert", "users_db", error=str(type(e).__name__))
            raise DatabaseException(
                "User creation failed",
                log_details=f"Error creating user: {e!s}"
            )

    def authenticate_user(self, username: str, password: str):
        """Authenticates user with case-insensitive email lookup."""
        normalized_email = username.lower()
        user = self.db.find_one({"email": normalized_email})

        if not user:
            logger.warning(f"Failed login: user {normalized_email} not found")
            return None

        if user.get('hashed_password') == "PENDING":
            logger.warning(f"Failed login: user {normalized_email} password PENDING")
            return None

        logger.debug(f"[AUTH] PASSWORD CHECK - email: {normalized_email}, password_len: {len(password)}, password_repr: {password!r}")
        logger.debug(f"[AUTH] HASH stored: {user['hashed_password']}")

        if not verify_password(password, user['hashed_password']):
            logger.warning(f"Failed login: invalid password for {normalized_email}")
            return None

        # Convert BSON types for Pydantic compatibility
        user["_id"] = str(user["_id"])
        for field in ["organism_id", "group_id"]:
            if user.get(field):
                user[field] = str(user[field])

        return UserInDB(**user)

    def get_user_by_email(self, email: str):
        """Fetches user with case-insensitive search."""
        normalized_email = email.lower()
        user = self.db.find_one({'email': normalized_email})
        if user is None:
            raise ResourceNotFoundException(
                "User",
                log_details=f"User not found by email: {normalized_email}"
            )
        return self._serialize(user)

    def update_user(self, email: str, user: UserUpdate) -> dict:
        """Updates user ensuring email remains lowercase if changed."""
        normalized_old_email = email.lower()
        original_data = user.model_dump(exclude_unset=True)
        update_data = {}

        if "email" in original_data:
            new_email = original_data["email"].lower()
            if not new_email:
                raise HTTPException(status_code=400, detail="Email cannot be empty")
            update_data["email"] = new_email

        if "roles" in original_data:
            update_data["roles"] = original_data["roles"] or [DEFAULT_ROLE]

        if "is_active" in original_data:
            update_data["is_active"] = original_data["is_active"]

        if update_data:
            self.db.update_one({"email": normalized_old_email}, {"$set": update_data})
        else:
            raise HTTPException(status_code=400, detail="No valid fields provided")

        search_email = update_data.get("email", normalized_old_email)
        return self.db.find_one({"email": search_email})

    def set_user_active(self, email: str):
        self.db.update_one({"email": email.lower()}, {"$set": {"is_active": True}})

    def set_user_inactive(self, email: str):
        self.db.update_one({"email": email.lower()}, {"$set": {"is_active": False}})

    def get_user(self, user_id: str) -> dict:
        return self._serialize(self._get_by_id(user_id))

    def get_all_users(self):
        return self._serialize_list(self._list())

    def get_users_by_organism(self, organism_id) -> list[dict]:
        """
        Fetch all users in a specific organization.

        Args:
            organism_id: Organization ObjectId or string ID

        Returns:
            List of user documents with _id, email, organism_id fields
        """
        from bson import ObjectId
        from bson.errors import InvalidId

        # Try to convert to ObjectId in case it's stored that way
        try:
            org_query_id = ObjectId(organism_id)
        except (ValueError, InvalidId):
            org_query_id = organism_id

        # Query with both ObjectId and string variants for flexibility
        users = self.db.find(
            {"organism_id": {"$in": [org_query_id, str(org_query_id)]}},
            {"_id": 1, "email": 1, "organism_id": 1}
        )
        return self._serialize_list(list(users))

    def delete_user(self, user_id: str) -> bool:
        deleted = self._delete(user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="User not found")
        return True
