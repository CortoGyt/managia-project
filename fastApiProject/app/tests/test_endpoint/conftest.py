"""
Fixtures pytest pour les tests d'endpoint.
Fournit des fixtures de requête/réponse, des clients authentifiés, des usines et des données de test CSV.
"""

import pytest
from app.api.endpoints.login import limiter


@pytest.fixture
def donnees_commentaire_exemple():
    """Fournit des données d'exemple pour les tests de commentaires (noms de champs en français conservés conformément au contrat API)."""
    return {
        "titre": "Test Comment",
        "rating": 5,
        "contenu": "This is a test comment",
        "page_id": "test-page-123"
    }


# ============================================================================
# RATE-LIMITING TEST FIXTURE
# ============================================================================

@pytest.fixture
def activer_limitation_debit_pour_test():
    """Active la limitation de débit pour les tests spécifiques qui doivent vérifier le comportement de la limitation de débit.

    Bascule directement l’attribut limiter.enabled, puisque le Limiter de slowapi
    évalue le `enabled` une fois au moment de la construction - définir la
    variable d’environnement DISABLE_RATE_LIMIT après l’importation n’a aucun effet sur une
    instance de limiteur.

    Utilisation :
        def test_rate_limited(self, client, activer_limitation_debit_pour_test) :
            # La limitation de débit sera active pour ce test
            ...
    """
    original_value = limiter.enabled
    limiter.enabled = True
    yield
    limiter.enabled = original_value
