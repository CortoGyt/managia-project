"""
Fixtures pytest pour les tests d'endpoint.
Fournit des fixtures de requête/réponse, des clients authentifiés, des usines et des données de test CSV.
"""

import os

import pytest

from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)

# ============================================================================
# AUTOUSE FIXTURE : Mock du service mail pour les tests d'endpoint
# ============================================================================

@pytest.fixture(autouse=True)
def _mock_mail_send(monkeypatch, request):
    """Autouse fixture pour mocker MailService.send_invite dans les tests d'endpoint.

    Exceptions : les tests qui vérifient spécifiquement le comportement de `MailService` (fichiers
    nommés `test_mailer_unit.py` ou `test_mailer_unit_from_unit_tests.py`) doivent
    exécuter la véritable implémentation, donc nous sautons le monkeypatch pour eux.
    """
    skip_modules = ("test_mailer_unit.py", "test_mailer_unit_from_unit_tests.py")
    # Préférer une vérification du chemin du système de fichiers (plus robuste que la correspondance de chaîne nodeid)
    fspath = None
    try:
        fspath = getattr(request, "fspath", None) or getattr(request, "node", None) and getattr(request.node, "fspath", None)
    except Exception:  # noqa: BLE001
        fspath = None
    basename = os.path.basename(str(fspath)) if fspath else ""
    if basename in skip_modules:
        # ne pas mocker dans les tests unitaires du mailer
        yield
        return

    try:
        from app.services.mail_service import MailService

        def _fake_send_invite(self, email: str, session_name: str):
            return {"mail_response": {"mock": True, "to": email}}

        monkeypatch.setattr(MailService, "send_invite", _fake_send_invite)
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Could not mock MailService.send_invite: {e}")
    yield


@pytest.fixture
def sample_comment_data():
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
def enable_rate_limit_for_test():
    """Active la limitation de débit pour les tests spécifiques qui doivent vérifier le comportement de la limitation de débit.

    Bascule directement l’attribut limiter.enabled, puisque le Limiter de slowapi
    évalue le `enabled` une fois au moment de la construction - définir la
    variable d’environnement DISABLE_RATE_LIMIT après l’importation n’a aucun effet sur une
    instance de limiteur.

    Utilisation :
        def test_rate_limited(self, client, enable_rate_limit_for_test) :
            # La limitation de débit sera active pour ce test
            ...
    """
    from app.api.endpoints.login import limiter
    original_value = limiter.enabled
    limiter.enabled = True
    yield
    limiter.enabled = original_value
