from fastapi import HTTPException, status
from pymongo.errors import PyMongoError

from app.services.base import ServiceBase
from app.core.security import verify_sessions_token, hash_password
from app.core.validators import validate_password
from app.crud.users_crud import UserCRUD
from app.core.exceptions import AuthenticationException, AuthorizationException
from app.core.error_handler import log_security_event
from app.core.logger import get_logger
from app.models.users_model import UserInDB

logger = get_logger(__name__)


class AuthService(ServiceBase):
    """Authentication service.

    REFACTORED: Now extends ServiceBase for consistent MongoDB access.
    """
    def __init__(self):
        super().__init__()
        self.crud = UserCRUD()

    def authenticate(self, username: str, password: str) -> UserInDB:
        """
        Verify credentials and enforce account state rules.

        Returns UserInDB on success.
        Raises AuthenticationException or AuthorizationException on failure.
        """
        user = self.crud.authenticate_user(username, password)

        if not user:
            log_security_event("failed_login", username, reason="invalid_credentials")
            raise AuthenticationException(
                message="Invalid email or password",
                log_details=f"Failed login for user: {username}"
            )

        user_email = user.email if hasattr(user, "email") else user.get("email")
        is_configured = user.is_configured if hasattr(user, "is_configured") else user.get("is_configured", False)
        is_active = user.is_active if hasattr(user, "is_active") else user.get("is_active", True)

        if not is_configured:
            log_security_event("login_blocked", user_email, reason="account_not_configured")
            raise AuthenticationException(
                message="Your account setup is not complete. Please check your email.",
                log_details=f"Login blocked for unconfigured account: {user_email}"
            )

        if not is_active:
            log_security_event("login_blocked", user_email, reason="account_disabled")
            raise AuthorizationException(
                message="Your account has been disabled.",
                log_details=f"Login blocked for disabled account: {user_email}"
            )

        logger.info(f"User {user_email} authenticated successfully")
        return user

    def finalize_signup(self, token: str, password: str) -> dict:
        # Validate password meets security requirements FIRST (before token validation)
        # This way users get password error feedback immediately
        is_valid, error_message = validate_password(password)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=error_message,
            )

        try:
            email = verify_sessions_token(token)
        except (ValueError, KeyError, HTTPException):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le lien d'activation est invalide ou a expiré.",
            )

        users_col = self.get_collection("users_db")
        user = users_col.find_one({"email": email})
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur non trouvé.")

        if user.get("hashed_password") != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ce compte a déjà été configuré. Veuillez vous connecter normalement.",
            )

        result = users_col.update_one(
            {"email": email},
            {"$set": {"hashed_password": hash_password(password), "is_configured": True, "is_active": True}},
        )
        if result.modified_count == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erreur lors de la mise à jour du compte.",
            )
        return {"message": "Compte configuré avec succès."}
