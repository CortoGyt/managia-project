"""
Test unitaire : validate_model_allowed() quand allowed_models n'est pas présent dans
request.state (constat M3 de l'audit du 29/10/2026).

AVANT CE FIX : si une route de génération n'était pas ajoutée à
PreferenceMiddleware.PROTECTED_ROUTES, le middleware ne posait ni org_id ni
allowed_models sur request.state. validate_model_allowed() se rabattait alors sur un
repli improvisé (modèles par défaut de la config, ou tous les modèles actifs en base),
sans aucune notion d'organisme — la préférence réelle de l'organisme était ignorée en
silence. Le fallback échoue maintenant bruyamment (500) pour que l'oubli soit détecté
immédiatement plutôt qu'en production.
"""

from types import SimpleNamespace

import pytest
from app.api.dependencies import validate_model_allowed
from fastapi import HTTPException


class FakeURL:
    def __init__(self, path: str):
        self.path = path


class FakeRequest:
    """Simule une requête dont le middleware n'a PAS posé allowed_models/org_id."""

    def __init__(self):
        self.state = SimpleNamespace()
        self.url = FakeURL("/une/route/non-protegee")


class TestValidateModelAllowedSansMiddleware:
    def test_leve_une_erreur_500_explicite_si_allowed_models_absent(self):
        request = FakeRequest()

        with pytest.raises(HTTPException) as exc_info:
            validate_model_allowed(request, "gpt-4o-mini")

        assert exc_info.value.status_code == 500
        assert "PROTECTED_ROUTES" in exc_info.value.detail
