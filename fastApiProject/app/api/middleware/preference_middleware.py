import re
from typing import ClassVar

from app.api.dependencies import get_user_roles_from_email
from app.core.config import settings
from app.core.logger import get_logger
from app.crud.organismes_crud import OrganismeCRUD
from app.crud.preferences_crud import preferences_crud
from fastapi import Request
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware

logger = get_logger(__name__)


class PreferenceMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate org existence and load allowed models for each request.
    Adds org_id and allowed_models to request.state for downstream use.
    """

    # Routes that don't require org context
    SKIP_ROUTES: ClassVar[list[str]] = [
        "/docs",
        "/openapi.json",
        "/health",
        "/redoc",
        "/auth",  # Auth endpoints don't need org context
        # User-specific endpoints that don't need org validation (just auth)
        "/prompts/list_prompt_user",
        "/prompts/list_prompts_page",  # Also doesn't need org
        "/prompts/list_comparisons_user",
        "/images/fetch_images_user",
        "/videos/fetch_videos_user",
    ]

    # Routes that require org context
    PROTECTED_ROUTES: ClassVar[list[str]] = [
        "/prompts/create_prompt",  # Create conversation/prompt
        "/prompts/compare",  # Model comparison
        "/images/generate-image",  # Image generation
        "/videos/generate-video"  # Video generation
    ]

    async def dispatch(self, request: Request, call_next):
        logger.info(f"[PreferenceMiddleware] Path: {request.url.path} | Method: {request.method}")

        # 1. Handle CORS preflight requests - let FastAPI CORS middleware handle them
        if request.method == "OPTIONS":
            logger.info("[OK] Skipping CORS preflight (OPTIONS) request")
            return await call_next(request)

        # Normalize path to remove /api prefix for route matching
        normalized_path = self._normalize_path(request.url.path)
        logger.info(f"Normalized path: {normalized_path}")

        # 2. Skip docs/auth routes - these don't need org context
        for skip_route in self.SKIP_ROUTES:
            if normalized_path.startswith(skip_route):
                logger.info(f"[OK] Skipping {skip_route} route")
                return await call_next(request)

        # 2. Check if route requires org context
        requires_org = False
        for protected_route in self.PROTECTED_ROUTES:
            if normalized_path.startswith(protected_route):
                requires_org = True
                logger.info(f"[OK] Route requires org context: {protected_route}")
                break

        if requires_org:
            # Check if user is SuperAdmin FIRST (SuperAdmin bypass org requirement)
            email = self._extract_user_email_from_jwt(request)
            if email:
                roles = get_user_roles_from_email(email)
                logger.info(f"[AUTH] User email: {email}, roles: {roles}")

                if "SuperAdmin" in roles:
                    logger.info("[OK] SuperAdmin detected - bypassing org check, loading ALL models")
                    request.state.org_id = "superadmin"
                    all_models = self._get_all_active_models(request)
                    request.state.allowed_models = all_models
                    logger.info(f"[OK] SuperAdmin allowed_models: {request.state.allowed_models}")
                    response = await call_next(request)
                    return response

            # Not SuperAdmin → require org_id
            org_id = self._extract_org_id(request)
            logger.info(f"[INSPECT] Extracted org_id: {org_id}")

            if not org_id:
                logger.error(f"[ERROR] No org_id found for protected route {request.url.path}")
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Missing Organization ID. Provide via X-Organism-ID header or org_id query param"}
                )

            try:
                # 3. Verify org exists
                organisms_crud = OrganismeCRUD()
                org = organisms_crud.get_organisme(org_id)
                if not org:
                    logger.error(f"[ERROR] Organism not found: {org_id}")
                    return JSONResponse(
                        status_code=404,
                        content={"detail": f"Organism '{org_id}' not found"}
                    )

                # 4. Get allowed models (cache → DB → defaults)
                allowed_models = await preferences_crud.get_allowed_models_for_org(org_id)
                logger.info(f"[OK] Loaded allowed_models for {org_id}: {allowed_models}")

                # 5. Add to request context
                request.state.org_id = org_id
                request.state.allowed_models = allowed_models
                logger.info(f"[OK] Set request.state.org_id={org_id}, request.state.allowed_models={allowed_models}")

            except Exception:
                # INTENTIONAL: Catch unexpected errors as fallback
                # Log full traceback for debugging
                logger.exception(f"[ERROR] Unexpected error during org validation for {org_id}")
                return JSONResponse(
                    status_code=500,
                    content={"detail": "Internal server error during org validation"}
                )

        response = await call_next(request)
        return response

    def _normalize_path(self, path: str) -> str:
        """Remove /api prefix if present for route matching."""
        if path.startswith("/api"):
            return path[4:]
        return path

    def _extract_user_email_from_jwt(self, request: Request) -> str | None:
        """Extract user email from JWT token in cookie or header."""
        try:
            # Try cookie first (most secure)
            token = request.cookies.get("access_token")
            if not token:
                # Try Authorization header
                auth_header = request.headers.get("Authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header[7:]

            if not token:
                logger.debug("No JWT token found in cookie or header")
                return None

            payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
            email = payload.get("sub")
            if email:
                logger.info(f"  - Email from JWT: {email}")
                return email
        except JWTError as e:
            logger.warning(f"Failed to decode JWT: {str(e)[:50]}")
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: graceful degradation, fallback to None on any JWT parsing failure
            # Handle unexpected JWT parsing errors gracefully
            logger.warning(f"Error extracting email from JWT: {e}")

        return None

    def _get_all_active_models(self, request: Request) -> list:
        """Get all active models for SuperAdmin (from DB only)."""
        try:
            # For SuperAdmin, query DB via ModelCRUD singleton for ALL active models (not limited to config)
            model_crud = request.app.state.model_crud
            models = model_crud.list_models()
            all_models = []
            for m in models:
                if m.get("model_id"):
                    all_models.append(m.get("model_id"))
            logger.info(f"[OK] Loaded {len(all_models)} active models from DB for SuperAdmin")
            return all_models
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: graceful degradation, fallback to [] on model DB query failure
            # Non-blocking: return empty list if DB query fails, middleware continues
            logger.error(f"Error loading all active models for SuperAdmin: {e}")
            return []

    def _extract_org_id(self, request: Request) -> str | None:
        """
        Extract org_id from (in priority order):
        1. X-Organism-ID header
        2. org_id query param
        3. URL path (for /organismes/{org_id}/... routes)
        4. JWT token (user's organism_id field)

        Returns org_id as string or None.
        """
        # Try header first
        org_id = request.headers.get("X-Organism-ID")
        if org_id:
            logger.info(f"  - org_id from header: {org_id}")
            return org_id

        # Try query param
        org_id = request.query_params.get("org_id")
        if org_id:
            logger.info(f"  - org_id from query param: {org_id}")
            return org_id

        # Try URL path (/organismes/{org_id}/...)
        normalized_path = self._normalize_path(request.url.path)
        match = re.match(r"^/organismes/([^/]+)", normalized_path)
        if match:
            org_id = match.group(1)
            logger.info(f"  - org_id from URL path: {org_id}")
            return org_id

        # Try JWT token (user's organism_id)
        try:
            email = self._extract_user_email_from_jwt(request)
            if email:
                from app.crud.users_crud import UserCRUD
                user_crud = UserCRUD()
                user = user_crud.get_user_by_email(email=email)
                if user and user.get("organism_id"):
                    org_id = str(user.get("organism_id"))
                    logger.info(f"  - org_id from JWT user.organism_id: {org_id}")
                    return org_id
        except Exception as e:  # noqa: BLE001
            # INTENTIONAL: graceful degradation, fallback to None on JWT user lookup failure
            # Gracefully handle any errors during JWT token processing
            logger.debug(f"Could not extract org_id from JWT: {e}")

        return None
