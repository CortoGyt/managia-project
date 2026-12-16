"""
Test : chaque entrée de SKIP_ROUTES et de PROTECTED_ROUTES du
PreferenceMiddleware correspond au préfixe d'au moins une route réelle de l'application.

Une route renommée sans mise à jour de ces listes fait échouer le test : l'entrée ne protégerait plus rien
(ou n'exempterait plus rien) sans que personne ne s'en aperçoive.

/docs, /openapi.json et /redoc sont fournis par FastAPI (désactivés en prod pour les deux premiers) : ils ne sont
pas vérifiés ici.
"""

import pytest
from app.api.middleware.preference_middleware import PreferenceMiddleware

ROUTES_FASTAPI_INTEGREES = {"/docs", "/openapi.json", "/redoc"}


@pytest.fixture
def chemins_des_routes(client):
    """Chemins de toutes les routes de l'application (préfixes des routeurs inclus)."""
    chemins = []
    for route in client.app.routes:
        if hasattr(route, "path"):
            chemins.append(route.path)
    return chemins


def _entrees_sans_route(entrees, chemins):
    sans_route = []
    for entree in entrees:
        if entree in ROUTES_FASTAPI_INTEGREES:
            continue
        trouvee = False
        for chemin in chemins:
            if chemin.startswith(entree):
                trouvee = True
                break
        if not trouvee:
            sans_route.append(entree)
    return sans_route


class TestRoutesDuMiddlewarePreferences:
    def test_chaque_route_exemptee_existe(self, chemins_des_routes):
        orphelines = _entrees_sans_route(PreferenceMiddleware.SKIP_ROUTES, chemins_des_routes)
        assert orphelines == [], f"Entrées de SKIP_ROUTES sans route correspondante : {orphelines}"

    def test_chaque_route_protegee_existe(self, chemins_des_routes):
        orphelines = _entrees_sans_route(PreferenceMiddleware.PROTECTED_ROUTES, chemins_des_routes)
        assert orphelines == [], f"Entrées de PROTECTED_ROUTES sans route correspondante : {orphelines}"
