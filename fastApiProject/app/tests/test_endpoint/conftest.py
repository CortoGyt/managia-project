"""
Fixtures pytest pour les tests d'endpoint.
Fournit des fixtures de requête/réponse, des clients authentifiés, des usines et des données de test CSV.
"""

import os
from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.security import hash_password

logger = get_logger(__name__)

# Redéfinir les constantes pour l'indépendance des tests d'endpoint
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()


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


# ============================================================================
# FIXTURES DE REQUÊTE/RÉPONSE
# ============================================================================

@pytest.fixture
def superadmin_credentials():
    """Fournit les identifiants par défaut du superadmin."""
    return {
        "email": "test.superadmin@test.com",
        "password": "testtest"  # pragma: allowlist secret
    }


@pytest.fixture
def formateur_credentials():
    """Fournit les identifiants par défaut du formateur."""
    return {
        "email": "test.formateur@test.com",
        "password": "testtest"  # pragma: allowlist secret
    }


@pytest.fixture
def sample_comment_data():
    """Fournit des données d'exemple pour les tests de commentaires (noms de champs en français conservés conformément au contrat API)."""
    return {
        "titre": "Test Comment",
        "rating": 5,
        "contenu": "This is a test comment",
        "page_id": "test-page-123"
    }


@pytest.fixture
def sample_prompt_data():
    """Fournit des données d'exemple pour les tests de prompts."""
    return {
        "user_prompt": "What is machine learning?",
        "answer": "Machine learning is...",
        "is_active": True,
        "model_used": "gpt-4o-mini"
    }


# ============================================================================
# FIXTURES D'EN-TÊTE D'AUTHENTIFICATION
# ============================================================================

@pytest.fixture
def headers_superadmin(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}


@pytest.fixture
def superadmin_headers(login_tokens):
    """Fournit les en-têtes d'authentification pour l'utilisateur superadmin avec le contexte de l'organisation (Option C)."""
    token = login_tokens.get("superadmin")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def admin_headers(login_tokens):
    """Fournit les en-têtes d'authentification pour l'utilisateur admin avec le contexte de l'organisation (Option C)."""
    token = login_tokens.get("admin")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def formateur_headers(login_tokens):
    """Fournit les en-têtes d'authentification pour l'utilisateur formateur avec le contexte de l'organisation (Option C)."""
    token = login_tokens.get("formateur")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def student_headers(login_tokens):
    """Fournit les en-têtes d'authentification pour l'utilisateur student avec le contexte de l'organisation (Option C)."""
    token = login_tokens.get("student")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


# ============================================================================
# FIXTURES DE CLIENT AUTHENTIFIÉ
# ============================================================================

@pytest.fixture
def authenticated_client(client, admin_headers):
    """Retourne le client de test avec les en-têtes d'authentification admin pré-appliqués."""
    client.headers.update(admin_headers)
    return client


@pytest.fixture
def authenticated_superadmin_client(client, superadmin_headers):
    """Retourne le client de test avec les en-têtes d'authentification superadmin pré-appliqués."""
    client.headers.update(superadmin_headers)
    return client


# ============================================================================
# FIXTURES UTILITAIRES POUR LES TESTS D'ENDPOINTS
# ============================================================================

@pytest.fixture
def org_id_str():
    """Retourne l'ID de l'organisation de test sous forme de chaîne (pour les tests d'endpoints)."""
    return str(ID_ORG_TEST)


# ============================================================================
# FIXTURES DE FACTORY (Nettoyage automatique via doc_tracker)
# ============================================================================

@pytest.fixture
def db_user_factory(mongo_access, doc_tracker):
    """Factory pour créer des utilisateurs de test dans MongoDB, nettoyés automatiquement après le test."""
    def _create_user(email=None, roles=None, password="TestPassword123!", matricule=None, **kwargs):  # pragma: allowlist secret
        email = email or f"testuser.{ObjectId()}@test.com"
        roles = roles or ["Formé"]
        matricule = matricule or f"TEST-{ObjectId()}"

        user_data = {
            "email": email,
            "nom": "Test",
            "prenom": "User",
            "hashed_password": hash_password(password),
            "is_active": True,
            "is_configured": True,
            "roles": roles,
            "organization_id": ID_ORG_TEST,
            "matricule": matricule,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.users_collection.insert_one(user_data)
        doc_tracker.track("users", result.inserted_id)  # Enable auto-cleanup!

        # Renvoie le document inséré avec ObjectId tel quel (le client sérialise si nécessaire)
        return mongo_access.users_collection.find_one({"_id": result.inserted_id})

    return _create_user


@pytest.fixture
def db_group_factory(mongo_access, doc_tracker):
    """Factory pour créer des groupes de test dans MongoDB, nettoyés automatiquement après le test."""
    def _create_group(name=None, organism_id=None, **kwargs):
        name = name or f"test-group-{ObjectId()}"
        organism_id = organism_id or ID_ORG_TEST

        group_data = {
            "name": name,
            "organism_id": organism_id,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.group_collection.insert_one(group_data)
        doc_tracker.track("group", result.inserted_id)  # Nettoyage automatique activé

        # Renvoie le document inséré avec ObjectId tel quel
        return mongo_access.group_collection.find_one({"_id": result.inserted_id})

    return _create_group


@pytest.fixture
def db_session_factory(mongo_access, doc_tracker):
    """Factory pour créer des sessions de test dans MongoDB, nettoyées automatiquement après le test."""
    def _create_session(name=None, organism_id=None, **kwargs):
        name = name or f"test-session-{ObjectId()}"
        organism_id = organism_id or ID_ORG_TEST

        session_data = {
            "name": name,
            "organism_id": organism_id,
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.sessions_collection.insert_one(session_data)
        doc_tracker.track("sessions", result.inserted_id)  # Nettoyage automatique activé ! (utiliser 'sessions' et non 'session')

        # Renvoie le document inséré avec ObjectId tel quel
        return mongo_access.sessions_collection.find_one({"_id": result.inserted_id})

    return _create_session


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
