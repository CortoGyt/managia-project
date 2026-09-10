
from app.core.config import settings
from app.core.exceptions import ResourceNotFoundException
from app.core.logger import get_logger
from app.crud.users_crud import UserCRUD
from app.models.token import TokenData
from app.models.users_model import UserDisplay
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import ValidationError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token", auto_error=False)

user_crud = UserCRUD()
logger = get_logger(__name__)


def get_user_roles_from_email(email: str) -> list[str]:
    """
    Get user roles from email only. Used by middleware to check SuperAdmin status.
    Returns empty list if user not found.
    """
    try:
        user = user_crud.get_user_by_email(email=email)
        if user:
            return user.get("roles", [])
    except ResourceNotFoundException:
        # Expected case: user not found (not an error, just normal lookup)
        logger.debug(f"User not found for email lookup: {email}")
        return []
    except Exception:
        # INTENTIONAL: Broad catch for dependency robustness
        # Gracefully handle unexpected errors (DB down, network issues, etc.)
        logger.exception(f"Unexpected error fetching user roles for {email}")
        return []


def extract_token_from_request(
    request: Request,
    token_from_header: str | None = Depends(oauth2_scheme)
) -> str:
    """
    Extract JWT token from either:
    1. Authorization header (Bearer token) - for backward compatibility
    2. HttpOnly cookie (access_token) - recommended method

    Priority: Cookie > Header

    Args:
        request: FastAPI request object
        token_from_header: Token from Authorization header (if present)

    Returns:
        str: The JWT token

    Raises:
        HTTPException: If no token found in either location
    """
    # [OK] Priority 1: Check HttpOnly cookie (most secure)
    token_from_cookie = request.cookies.get("access_token")
    if token_from_cookie:
        logger.debug("Token extracted from HttpOnly cookie")
        return token_from_cookie

    # [OK] Priority 2: Check Authorization header (for backward compatibility)
    if token_from_header:
        logger.debug("Token extracted from Authorization header")
        return token_from_header

    # No token found
    logger.warning("No authentication token found in cookie or header")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No authentication credentials provided",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    request: Request,
    token_from_header: str | None = Depends(oauth2_scheme)
):
    """
    Récupère l'utilisateur actuel à partir du token JWT.

    Supports both:
    - HttpOnly cookie (access_token) - recommended
    - Authorization header (Bearer token) - backward compatibility

    Args:
        request (Request): FastAPI request object (for cookie access)
        token_from_header (Optional[str]): Token from header (if present)

    Returns:
        UserDisplay: L'utilisateur actuel.

    Raises:
        HTTPException: Si les informations du token ne sont pas valides.

    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Extract token from cookie or header
        token = extract_token_from_request(request, token_from_header)
    except HTTPException:
        raise credentials_exception

    try:
        payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            logger.warning("Token missing 'sub' claim")
            raise credentials_exception
        token_data = TokenData(email=username)
    except JWTError as e:
        logger.warning(f"Invalid JWT token: {str(e)[:50]}")  # Truncate for logging
        raise credentials_exception

    user = user_crud.get_user_by_email(email=token_data.email)
    if user is None:
        logger.warning(f"User not found for token: {token_data.email}")
        raise credentials_exception

    logger.debug("[get_current_user] Raw user from DB:")
    logger.debug(f"  - email: {user.get('email')}")
    logger.debug(f"  - _id: {user.get('_id')} (type: {type(user.get('_id')).__name__})")
    logger.debug(f"  - organism_id: {user.get('organism_id')} (type: {type(user.get('organism_id')).__name__})")
    logger.debug(f"  - roles: {user.get('roles')}")

    # Convert ObjectId fields to strings for Pydantic validation
    if "_id" in user:
        user["_id"] = str(user["_id"])
    if user.get("organism_id"):
        user["organism_id"] = str(user["organism_id"])

    # Remove group_id if present (Phase 1 refactoring: users no longer have direct group_id)
    # Users belong to groups via group_db.membres relationship
    if "group_id" in user:
        del user["group_id"]

    logger.debug("[get_current_user] After cleanup:")
    logger.debug(f"  - _id: {user.get('_id')} (type: {type(user.get('_id')).__name__})")
    logger.debug(f"  - organism_id: {user.get('organism_id')} (type: {type(user.get('organism_id')).__name__})")

    try:
        result = UserDisplay(**user)
        logger.debug("[OK] UserDisplay created successfully:")
        logger.debug(f"  - email: {result.email}")
        logger.debug(f"  - organism_id: {result.organism_id}")
        return result
    except (ValidationError, TypeError) as e:
        logger.error(f"Error creating UserDisplay from database user: {e}")
        logger.debug(f"User data: {user}")
        raise credentials_exception


def check_user_role(current_user: UserDisplay, required_roles: list[str]):
    """
    Vérifie si l'utilisateur actuel possède un des rôles requis.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.
        required_roles (List[str]): La liste des rôles requis pour accéder à la ressource.

    Raises:
        HTTPException: Si l'utilisateur n'a pas le rôle requis.
    """
    has_role = False
    for role in required_roles:
        if role in current_user.roles:
            has_role = True
            break
    if not has_role:
        raise HTTPException(status_code=403, detail="Access Denied: Insufficient permissions")

def get_current_superadmin(current_user: UserDisplay = Depends(get_current_user)):
    """
    Vérifie que l'utilisateur est superadmin.
    """
    check_user_role(current_user, required_roles=["SuperAdmin"])
    return current_user


def require_roles(*roles: str):
    """
    Factory that returns a FastAPI dependency enforcing role-based access.

    Usage:
        current_user: UserDisplay = Security(require_roles("SuperAdmin", "Admin"))

    Args:
        *roles: One or more role names. The authenticated user must have at least one.

    Returns:
        A callable dependency that resolves to the authenticated UserDisplay or raises 403.
    """
    async def role_checker(current_user: UserDisplay = Depends(get_current_user)) -> UserDisplay:
        has_role = False
        for role in roles:
            if role in current_user.roles:
                has_role = True
                break
        if not has_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: Insufficient permissions",
            )
        return current_user

    # Give each closure a unique __name__ so FastAPI's dependency cache
    # treats require_roles("Admin") and require_roles("SuperAdmin") as distinct.
    role_checker.__name__ = f"require_roles_{'_'.join(roles)}"
    return role_checker


def validate_model_allowed(request: Request, model_id: str) -> None:
    """
    Validate that the requested model is in the organization's allowed models list.

    Args:
        request (Request): FastAPI request object with state.allowed_models
        model_id (str): The model ID to validate

    Raises:
        HTTPException: 403 if model not in allowed_models
    """
    from app.core.config import load_model_config

    logger.info(f"[validate_model_allowed] Validating model: {model_id}")

    allowed_models = getattr(request.state, "allowed_models", None)
    org_id = getattr(request.state, "org_id", None)

    logger.info(f"  - org_id from request.state: {org_id}")
    logger.info(f"  - allowed_models from middleware: {allowed_models}")

    # If middleware didn't set allowed_models, use defaults from config or DB
    if allowed_models is None:
        logger.warning("[ERROR] No allowed_models in request.state, attempting fallback")
        try:
            logger.info("Attempting to load models from config file...")
            config = load_model_config()
            defaults = []
            for model_list in config["defaults"].values():
                defaults.extend(model_list)
            allowed_models = defaults
            logger.info(f"Loaded {len(allowed_models)} models from config: {allowed_models}")

            # If config is empty, also try DB
            if not allowed_models:
                logger.warning("Config returned empty models list, falling back to DB...")
                raise ValueError("Empty config")
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: Broad catch for config loading fallback
            # Retry with DB if config loading fails unexpectedly
            logger.warning(f"Could not load default models from config: {e}")
            # Fallback: Try loading all active models from MongoDB via ModelCRUD singleton
            try:
                logger.info("Attempting to load active models from MongoDB...")
                model_crud = request.app.state.model_crud
                logger.info("ModelCRUD singleton retrieved, querying active models...")

                # Query and immediately convert to list
                models_list = model_crud.list_models()
                logger.info(f"Found {len(models_list)} active model documents in DB")

                allowed_models = [m.get("model_id") for m in models_list if m.get("model_id")]
                logger.info(f"Extracted model_ids: {allowed_models}")

                if allowed_models:
                    logger.info(f"[OK] Using active models from DB: {allowed_models}")
                else:
                    logger.error("No active models found in DB - allowed_models is empty!")
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Model validation unavailable (no models in DB)",
                    )
            except HTTPException:
                raise
            except Exception:
                # INTENTIONAL: Broad catch for DB fallback error handling
                # Log critical error but still provide meaningful HTTP response
                logger.exception("CRITICAL: Could not load models from DB")
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Model validation unavailable (DB error)",
                )

    if model_id not in allowed_models:
        logger.error(f"[ERROR] [validate_model_allowed] Model '{model_id}' NOT in allowed_models: {allowed_models}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Model '{model_id}' is not allowed",
        )

    logger.info(f"[OK] [validate_model_allowed] Model '{model_id}' IS allowed")


# ============================================================================
# USER-LEVEL MODEL RIGHTS ENFORCEMENT (Session-based allocation)
# ============================================================================

async def validate_model_rights(
    current_user: UserDisplay,
    model_id: str,
    db_client=None
) -> None:
    """
    Enforce user-level session-based model rights (Option C).

    LOGIC:
    - Admin/SuperAdmin: Bypass entirely (org-level check is sufficient)
    - Formé/Formateur: Must have model_id in their resolved session rights at current timestamp

    Args:
        current_user: Authenticated user (UserDisplay from Security dependency)
        model_id: The model ID to validate
        db_client: MongoDB client (optional, fetched from connector if not provided)

    Raises:
        HTTPException: 403 if non-Admin/SuperAdmin user lacks this model in resolved rights
    """
    # Step 1: Check role   Admin/SuperAdmin bypass
    if "Admin" in current_user.roles or "SuperAdmin" in current_user.roles:
        logger.info(
            f"[validate_model_rights] User {current_user.email} is Admin/SuperAdmin, "
            f"bypassing allocation check for model '{model_id}'"
        )
        return  # ← BYPASS FOR ADMIN/SUPERADMIN

    # Step 2: For Formé/Formateur, resolve rights at current timestamp
    logger.info(
        f"[validate_model_rights] User {current_user.email} is Formé/Formateur, "
        f"checking session allocation for model '{model_id}'"
    )

    from datetime import datetime, timezone

    from app.connector.connectorBDD import MongoAccess
    from app.services.model_rights_resolver import resolve_model_rights

    if db_client is None:
        mongo = MongoAccess()
        db_client = mongo.db

    try:
        # Resolve rights at current timestamp
        model_rights = resolve_model_rights(
            user_id=str(current_user.id),
            timestamp=datetime.now(timezone.utc),
            db_client=db_client,
            user_roles=current_user.roles,
            user_org_id=str(current_user.organism_id) if current_user.organism_id else None
        )

        # Step 3: Check if requested model is in resolved rights
        if model_id not in model_rights:
            available_str = ", ".join(sorted(model_rights)) if model_rights else "aucun"
            logger.warning(
                f"[validate_model_rights] User {current_user.email} requested model '{model_id}' "
                f"but it's not in their resolved rights: {model_rights}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Vous n'avez pas accès à ce modèle dans votre session actuelle. "
                       f"Modèles disponibles: {available_str}"
            )

        logger.info(
            f"[validate_model_rights] Model '{model_id}' IS in user's resolved rights"
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            f"[validate_model_rights] Error resolving model rights for {current_user.email}"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de la validation de l'accès au modèle"
        )


# ============================================================================
# BUDGET ENFORCEMENT DEPENDENCY
# ============================================================================

# Hardcoded for now (single global tier). If multi-tier subscriptions are
# introduced later, this should move to a per-org/per-user value stored
# in preference_db (same pattern as allowed_models), not stay a constant.
MONTHLY_BUDGET_CAP_EUR = 20.0


async def check_budget(
    response: Response,
    current_user: UserDisplay = Depends(get_current_user),
) -> UserDisplay:
    """
    Check if the user has exceeded their monthly budget.

    If budget is exceeded, raises HTTP 402 (Payment Required).
    If usage is >= 95% of cap (but under cap), sets warning headers:
      - X-Budget-Warning: "true"
      - X-Budget-Remaining: "<amount>"

    Otherwise, allows through normally.

    Args:
        response: FastAPI Response object (to set headers)
        current_user: Authenticated user (dependency)

    Returns:
        The authenticated user, if budget check passes

    Raises:
        HTTPException (402): If usage >= cap
    """
    from app.crud.usage_crud import UsageCRUD

    usage_crud = UsageCRUD()
    usage_data = await usage_crud.get_current_month_usage(current_user.email)
    total_cost = usage_data.get("total_cost", 0.0)

    logger.debug(f"[INSPECT] [check_budget] User: {current_user.email}, Usage: €{total_cost}, Cap: €{MONTHLY_BUDGET_CAP_EUR}")

    # Hard block if at or over budget
    if total_cost >= MONTHLY_BUDGET_CAP_EUR:
        logger.warning(f"[ERROR] [check_budget] User {current_user.email} exceeded budget: €{total_cost} >= €{MONTHLY_BUDGET_CAP_EUR}")
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Monthly budget exceeded. Your usage this month is €{round(total_cost, 2)}, limit is €{MONTHLY_BUDGET_CAP_EUR}."
        )

    # Warning if at 95% of budget (but still under cap)
    warning_threshold = 0.95 * MONTHLY_BUDGET_CAP_EUR
    if total_cost >= warning_threshold:
        remaining = MONTHLY_BUDGET_CAP_EUR - total_cost
        logger.info(f"[WARNING]  [check_budget] User {current_user.email} at {round(100 * total_cost / MONTHLY_BUDGET_CAP_EUR, 1)}% of budget")
        response.headers["X-Budget-Warning"] = "true"
        response.headers["X-Budget-Remaining"] = str(round(remaining, 2))

    return current_user
