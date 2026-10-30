"""
Test de B6 (audit du 30/10/2026) : chaque entrée de SKIP_ROUTES et de PROTECTED_ROUTES du
PreferenceMiddleware correspond au préfixe d'au moins une route réelle de l'application.

Avant le correctif, SKIP_ROUTES contenait /images/fetch_images_user et /videos/fetch_videos_user, qui n'existent
pas (les vraies routes sont /images/user-images/ et /videos/user-videos/). Le test protège aussi contre une dérive
future : une route renommée sans mise à jour de la liste fait échouer le test.

/docs, /openapi.json et /redoc sont fournis par FastAPI (désactivés en prod pour les deux premiers) : ils ne sont
pas vérifiés ici.
"""

import pytest
from app.api.middleware.preference_middleware import PreferenceMiddleware

ROUTES_FASTAPI_INTEGREES = {"/docs", "/openapi.json", "/redoc"}


@pytest.fixture
def chemins_des_routes(client):
    """Chemins de toutes les routes de l'application (préfixes des routeurs inclus)."""
    return [route.path for route in client.app.routes if hasattr(route, "path")]


def _entrees_sans_route(entrees, chemins):
    return [
        entree
        for entree in entrees
        if entree not in ROUTES_FASTAPI_INTEGREES and not any(chemin.startswith(entree) for chemin in chemins)
    ]


class TestRoutesDuMiddlewarePreferences:
    def test_chaque_route_exemptee_existe(self, chemins_des_routes):
        orphelines = _entrees_sans_route(PreferenceMiddleware.SKIP_ROUTES, chemins_des_routes)
        assert orphelines == [], f"Entrées de SKIP_ROUTES sans route correspondante : {orphelines}"

    def test_chaque_route_protegee_existe(self, chemins_des_routes):
        orphelines = _entrees_sans_route(PreferenceMiddleware.PROTECTED_ROUTES, chemins_des_routes)
        assert orphelines == [], f"Entrées de PROTECTED_ROUTES sans route correspondante : {orphelines}"
