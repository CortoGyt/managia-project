from fastapi import HTTPException
from bson import ObjectId

from app.connector.connectorBDD import MongoAccess
from app.models.users_model import UserCreate, UserUpdate, UserInDB, DEFAULT_ROLE
from app.core.security import verify_password, hash_password
from app.core.logger import get_logger
from app.core.exceptions import DuplicateResourceException, ResourceNotFoundException, DatabaseException
from app.core.error_handler import log_security_event, log_database_error
import datetime

logger = get_logger(__name__)


class UserCRUD:
    def __init__(self):
        """
        Initialise une nouvelle instance de la classe UserCRUD pour gérer les opérations CRUD sur les utilisateurs.

        Args:
            users_db (Collection): Une instance de Collection de pymongo pointant vers la base de données des utilisateurs.
        """

        self.db = MongoAccess().users_collection

    def create_user(self, user_data: UserCreate):
        """
        Crée un nouvel utilisateur dans la base de données.

        Args:
            user_data (UserCreate): Les données de l'utilisateur à créer.

        Raises:
            DuplicateResourceException: Si l'email est déjà enregistré dans la base de données.

        Returns:
            dict: Les données de l'utilisateur créé avec hashed_password set to PENDING.
        """
        if self.db.find_one({"email": user_data.email}):
            log_database_error("insert", "users_db", error="duplicate_email")
            raise DuplicateResourceException(
                "Email",
                log_details=f"Attempted to create user with existing email: {user_data.email}"
            )
        
        user_data_dict = user_data.model_dump()
        
        # Remove password field (not stored) - hashed_password is already forced to "PENDING" by model validator
        user_data_dict.pop('password', None)
        
        # Ensure hashed_password is set to PENDING (should already be set by model validator)
        user_data_dict["hashed_password"] = "PENDING"
        
        user_data_dict["is_active"] = False 
        user_data_dict["created_at"] = datetime.datetime.utcnow()

        if "roles" not in user_data_dict or not user_data_dict["roles"]:
            user_data_dict["roles"] = [DEFAULT_ROLE]

        try:
            result = self.db.insert_one(user_data_dict)
            user_data_dict["_id"] = result.inserted_id
            logger.info(f"User created successfully with email hash: {hash(user_data.email) % 10000}")
            return user_data_dict
        except Exception as e:
            log_database_error("insert", "users_db", error=str(type(e).__name__))
            raise DatabaseException(
                "User creation failed",
                log_details=f"Error creating user: {str(e)}"
            )

    def authenticate_user(self, username: str, password: str):
        """
        Authentifie un utilisateur en vérifiant son nom d'utilisateur et son mot de passe.

        Args:
            username (str): Le nom d'utilisateur ou l'email de l'utilisateur.
            password (str): Le mot de passe de l'utilisateur.

        Returns:
            UserInDB: Une instance de UserInDB si l'authentification réussit.
            None: Si l'utilisateur n'est pas trouvé ou si le mot de passe est incorrect.
        """
        user = self.db.find_one({"email": username})

        if not user:
            logger.warning(f"Failed login attempt: user {username} not found")
            return None
        
        # Si le mot de passe n'est pas encore haché, on refuse l'auth direct
        if user.get('hashed_password') == "PENDING":
            logger.warning(f"Failed login attempt: user {username} password PENDING")
            return None
        
        if not verify_password(password, user['hashed_password']):
            logger.warning(f"Failed login attempt: invalid password for user {username}")
            return None
        
        logger.info(f"User {username} authenticated successfully")
        # Convert ObjectId fields to strings for Pydantic validation
        if "_id" in user:
            user["_id"] = str(user["_id"])
        if "organism_id" in user and user["organism_id"]:
            user["organism_id"] = str(user["organism_id"])
        if "group_id" in user and user["group_id"]:
            user["group_id"] = str(user["group_id"])
        return UserInDB(**user)

    def get_user(self, user_id: str) -> dict:
        """
        Récupère un utilisateur à partir de son identifiant.

        Args:
            user_id (str): L'identifiant de l'utilisateur à récupérer.

        Returns:
            dict: Un dictionnaire contenant les informations de l'utilisateur, ou None si l'utilisateur n'est pas trouvé.
        """
        return self.db.find_one({"_id": ObjectId(user_id)})

    def get_all_users(self):
        """
        Récupère tous les utilisateurs de la base de données.

        Returns:
            list: Une liste de tous les utilisateurs.
        """
        users = self.db.find()
        return list(users)

    def get_user_by_email(self, email: str):
        """
        Récupère un utilisateur par son adresse e-mail.

        Args:
            email (str): L'adresse e-mail de l'utilisateur à rechercher.

        Returns:
            dict: Un dictionnaire contenant les informations de l'utilisateur.

        Raises:
            ResourceNotFoundException: Si aucun utilisateur n'est trouvé avec l'adresse e-mail fournie.
        """
        user = self.db.find_one({'email': email})
        if user is None:
            raise ResourceNotFoundException(
                "User",
                log_details=f"User not found by email: {email}"
            )
        return user

    def update_user(self, email: str, user: UserUpdate) -> dict:
        """
        Met à jour les informations d'un utilisateur existant.

        Args:
            email (str): L'email de l'utilisateur à mettre à jour.
            user (UserUpdate): Un objet contenant les nouvelles informations de l'utilisateur.

        Returns:
            dict: Un dictionnaire représentant l'utilisateur mis à jour.

        Raises:
            HTTPException: Si l'email est vide ou si aucun champ valide n'est fourni pour la mise à jour.
        """
        original_data = user.model_dump(exclude_unset=True)
        update_data = {}

        if "email" in original_data:
            update_data["email"] = original_data["email"]
            if not update_data["email"]:
                raise HTTPException(status_code=400, detail="Email cannot be empty")

        if "roles" in original_data:
            update_data["roles"] = original_data["roles"]
            if not update_data["roles"]:
                update_data["roles"] = [DEFAULT_ROLE]

        if "is_active" in original_data:
            update_data["is_active"] = original_data["is_active"]

        if update_data:
            self.db.update_one({"email": email}, {"$set": update_data})
        else:
            raise HTTPException(status_code=400, detail="No valid fields provided for update")

        # Retourner l'utilisateur mis à jour
        # If email was updated, search by the new email; otherwise search by old email
        search_email = update_data.get("email", email)
        return self.db.find_one({"email": search_email})

    def delete_user(self, user_id: str) -> bool:
        """
        Supprime un utilisateur de la base de données.

        Args:
            user_id (str): L'identifiant de l'utilisateur à supprimer.

        Returns:
            bool: True si l'utilisateur a été supprimé avec succès.

        Raises:
            HTTPException: Si l'utilisateur avec l'identifiant donné n'est pas trouvé.
        """
        result = self.db.delete_one({"_id": ObjectId(user_id)})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="User not found")
        return True

    def set_user_active(self, email: str):
        """
        Active un utilisateur en définissant son statut 'is_active' à True.

        Args:
        email (str): L'adresse email de l'utilisateur à activer.

        Returns:
        None
        """
        self.db.update_one({"email": email}, {"$set": {"is_active": True}})

    def set_user_inactive(self, email: str):
        """
        Désactive un utilisateur en définissant son statut 'is_active' à False.

        Args:
        email (str): L'adresse e-mail de l'utilisateur à désactiver.

        Returns:
        None
        """
        self.db.update_one({"email": email}, {"$set": {"is_active": False}})