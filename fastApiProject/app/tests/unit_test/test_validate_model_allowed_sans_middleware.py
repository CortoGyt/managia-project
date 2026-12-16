"""
Test unitaire : valider_modele_autorise() quand allowed_models n'est pas présent dans request.state.

Le middleware ne pose org_id et allowed_models que pour les routes de PreferenceMiddleware.PROTECTED_ROUTES.
Une route de génération oubliée dans cette liste ne doit pas se rabattre sur des modèles par défaut (la
préférence de l'organisme serait ignorée en silence) : la validation échoue en 500, pour que l'oubli se
voie tout de suite.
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
        with pytest.raises(HTTPException) as erreur:
            valider_modele_autorise(FausseRequete(), "gpt-4o-mini")

        assert erreur.value.status_code == 500
        assert erreur.value.detail == "Validation des modèles indisponible : route non enregistrée dans PROTECTED_ROUTES"
