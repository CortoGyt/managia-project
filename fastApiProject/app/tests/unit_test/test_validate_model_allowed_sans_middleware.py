"""
Test unitaire : valider_modele_autorise() quand allowed_models n'est pas présent dans
request.state.

AVANT CE FIX : si une route de génération n'était pas ajoutée à
PreferenceMiddleware.PROTECTED_ROUTES, le middleware ne posait ni org_id ni
allowed_models sur request.state. valider_modele_autorise() se rabattait alors sur un
repli improvisé (modèles par défaut de la config, ou tous les modèles actifs en base),
sans aucune notion d'organisme — la préférence réelle de l'organisme était ignorée en
silence. Le fallback échoue maintenant bruyamment (500) pour que l'oubli soit détecté
immédiatement plutôt qu'en production.
"""

from types import SimpleNamespace

import pytest
from app.api.dependencies import valider_modele_autorise
from fastapi import HTTPException


class FausseUrl:
    def __init__(self, path: str):
        self.path = path


class FausseRequete:
    """Simule une requête dont le middleware n'a PAS posé allowed_models/org_id."""

    def __init__(self):
        self.state = SimpleNamespace()
        self.url = FausseUrl("/une/route/non-protegee")


class TestValidationDuModeleAutoriseSansMiddleware:
    def test_leve_une_erreur_500_explicite_si_allowed_models_absent(self):
        request = FausseRequete()

        with pytest.raises(HTTPException) as exc_info:
            valider_modele_autorise(request, "gpt-4o-mini")

        assert exc_info.value.status_code == 500
        assert "PROTECTED_ROUTES" in exc_info.value.detail
