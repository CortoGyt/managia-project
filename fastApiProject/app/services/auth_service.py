from app.crud.users_crud import UserCRUD
from app.core.exceptions import AuthenticationException, AuthorizationException
from app.core.error_handler import log_security_event
from app.core.logger import get_logger
from app.models.users_model import UserInDB

logger = get_logger(__name__)


class AuthService:
    def __init__(self):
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
