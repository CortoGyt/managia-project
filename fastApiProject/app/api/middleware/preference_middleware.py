from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.crud.preferences_crud import preferences_crud
from app.crud.organismes_crud import OrganismeCRUD
from app.core.logger import get_logger

logger = get_logger(__name__)


class PreferenceMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate org existence and load allowed models for each request.
    Adds org_id and allowed_models to request.state for downstream use.
    """

    # Routes that don't require org context
    SKIP_ROUTES = [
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
    PROTECTED_ROUTES = [
        "/organismes/",  # Organization management
        "/prompts/create_prompt",  # Create conversation/prompt
        "/prompts/compare",  # Model comparison
        "/images/generate-image",  # Image generation
        "/videos/generate-video"  # Video generation
    ]

    async def dispatch(self, request: Request, call_next):
        logger.info(f"🔍 [PreferenceMiddleware] Path: {request.url.path} | Method: {request.method}")

        # 1. Handle CORS preflight requests - let FastAPI CORS middleware handle them
        if request.method == "OPTIONS":
            logger.info(f"✓ Skipping CORS preflight (OPTIONS) request")
            return await call_next(request)

        # 2. Skip docs/auth routes - these don't need org context
        for skip_route in self.SKIP_ROUTES:
            if request.url.path.startswith(skip_route):
                logger.info(f"✓ Skipping {skip_route} route")
                return await call_next(request)

        # 2. Check if route requires org context
        requires_org = False
        for protected_route in self.PROTECTED_ROUTES:
            if request.url.path.startswith(protected_route):
                requires_org = True
                logger.info(f"✓ Route requires org context: {protected_route}")
                break

        if requires_org:
            # Extract org_id from header or query param
            org_id = self._extract_org_id(request)
            logger.info(f"🔍 Extracted org_id: {org_id}")

            if not org_id:
                logger.error(f"❌ No org_id found for protected route {request.url.path}")
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Missing Organization ID. Provide via X-Organism-ID header or org_id query param"}
                )

            try:
                # 3. Verify org exists
                organisms_crud = OrganismeCRUD()
                org = organisms_crud.get_organisme(org_id)
                if not org:
                    logger.error(f"❌ Organism not found: {org_id}")
                    return JSONResponse(
                        status_code=404,
                        content={"detail": f"Organism '{org_id}' not found"}
                    )

                # 4. Get allowed models (cache → DB → defaults)
                allowed_models = await preferences_crud.get_allowed_models_for_org(org_id)
                logger.info(f"✓ Loaded allowed_models for {org_id}: {allowed_models}")

                # 5. Add to request context
                request.state.org_id = org_id
                request.state.allowed_models = allowed_models
                logger.info(f"✓ Set request.state.org_id={org_id}, request.state.allowed_models={allowed_models}")

            except Exception as e:
                logger.error(f"❌ Middleware error for org {org_id}: {e}")
                return JSONResponse(
                    status_code=500,
                    content={"detail": "Internal server error during org validation"}
                )

        response = await call_next(request)
        return response

    def _extract_org_id(self, request: Request) -> str | None:
        """Extract org_id from X-Organism-ID header or org_id query param."""
        # Try header first
        org_id = request.headers.get("X-Organism-ID")
        if org_id:
            return org_id

        # Try query param
        org_id = request.query_params.get("org_id")
        if org_id:
            return org_id

        return None
