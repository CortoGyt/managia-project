"""
fixtures Pytest pour les tests d'intégration.
Les fixtures communes (en-têtes par rôle, usines d'utilisateurs, de groupes et de sessions) sont dans tests/conftest.py.
"""

import os
from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.security import hash_password

logger = get_logger(__name__)

# Redéfinir les constantes pour l'indépendance des tests d'intégration
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()


# ============================================================================
# AUTOUSE FIXTURE : Mock du service mail
# ============================================================================

@pytest.fixture(autouse=True)
def _mock_mail_send(monkeypatch, request):
    """Fixture autouse pour mocker MailService.send_invite dans les tests d'endpoint.

    Exceptions: les tests qui vérifient spécifiquement le comportement de `MailService` (fichiers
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
def db_organisme_factory(mongo_access, doc_tracker):
    """Factory pour créer des organismes de test dans MongoDB, automatiquement nettoyés après le test."""
    def _create_organisme(nom=None, org_code=None, **kwargs):
        nom = nom or f"Test Org {ObjectId()}"
        org_code = org_code or "TESTORG"

        organisme_data = {
            "nom": nom,
            "adresse": "1 Test Street",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": org_code,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.organismes_collection.insert_one(organisme_data)
        doc_tracker.track("organismes", result.inserted_id)  # Enable auto-cleanup!

        # Retourne le document inséré avec ObjectId tel quel
        return mongo_access.organismes_collection.find_one({"_id": result.inserted_id})

    return _create_organisme


@pytest.fixture
def session_qa_visibility_data(mongo_access, doc_tracker, login_tokens):
    """
    Créer 8 sessions de test (2 utilisateurs × 4 états d'allocation) pour la QA de la visibilité du menu.

    Retourne:
        dict: {
            "admin": {
                "zero": session_id,
                "partial": session_id,
                "full": session_id,
                "expired": session_id,
            },
            "formateur": {
                "zero": session_id,
                ...
            },
            "model_ids": {
                "text": [id1, id2],
                "image": [id3],
                "video": [id4],
            }
        }
    """

    # ========================================================================
    # STEP 1: requête des modèles réels à partir de models_config par type
    # ========================================================================

    models_by_type = {
        "text": [],
        "image": [],
        "video": [],
    }

    all_models = list(mongo_access.models_config_collection.find({"is_active": True}))

    for model in all_models:
        model_type = model.get("type")
        if model_type in models_by_type:
            models_by_type[model_type].append(model["model_id"])

    # Solution de repli : si aucun modèle actif, créer des modèles de test minimaux pour ce fixture
    if not any(models_by_type.values()):
        test_models = [
            {
                "model_id": "test-text-1",
                "provider": "test",
                "type": "text",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "test-image-1",
                "provider": "test",
                "type": "image",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "test-video-1",
                "provider": "test",
                "type": "video",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
        ]
        for model in test_models:
            result = mongo_access.models_config_collection.insert_one(model)
            doc_tracker.track("models_config", result.inserted_id)
            models_by_type[model["type"]].append(str(result.inserted_id))

    # ========================================================================
    # STEP 2: Obtenir ou créer des utilisateurs de test (admin, formateur)
    # ========================================================================

    # Récupérer l'utilisateur admin de test ou le créer s'il n'existe pas
    admin_user = mongo_access.users_collection.find_one({"email": "test.admin@test.com"})
    if not admin_user:
        admin_data = {
            "email": "qa-admin-visibility@test.com",
            "nom": "QA",
            "prenom": "Admin",
            "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
            "is_active": True,
            "is_configured": True,
            "roles": ["Admin"],
            "organism_id": ObjectId(ID_ORG_TEST),
            "matricule": "QA-ADMIN-001",
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.users_collection.insert_one(admin_data)
        doc_tracker.track("users", result.inserted_id)
        admin_user = mongo_access.users_collection.find_one({"_id": result.inserted_id})

    # Récupérer l'utilisateur formateur de test ou le créer s'il n'existe pas
    formateur_user = mongo_access.users_collection.find_one({"email": "test.formateur@test.com"})
    if not formateur_user:
        formateur_data = {
            "email": "qa-formateur-visibility@test.com",
            "nom": "QA",
            "prenom": "Formateur",
            "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
            "is_active": True,
            "is_configured": True,
            "roles": ["Formateur"],
            "organism_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "matricule": "QA-FORM-001",
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.users_collection.insert_one(formateur_data)
        doc_tracker.track("users", result.inserted_id)
        formateur_user = mongo_access.users_collection.find_one({"_id": result.inserted_id})

    admin_id = str(admin_user["_id"])
    formateur_id = str(formateur_user["_id"])

    # Ajouter les deux utilisateurs à la liste des membres du groupe pour l'accès aux sessions
    mongo_access.group_collection.update_one(
        {"_id": ID_GROUPE_TEST},
        {
            "$setOnInsert": {
                "_id": ID_GROUPE_TEST,
                "name": "qa-visibility-test-group",
                "organism_id": ID_ORG_TEST,
                "created_at": datetime.now(timezone.utc),
            },
            "$push": {"membres": {"$each": [admin_id, formateur_id]}},
        },
        upsert=True,
    )

    # ========================================================================
    # ÉTAPE 3 : Définir 4 états d'allocation avec des fenêtres temporelles DÉCALÉES
    # ========================================================================
    # CRITIQUE : Chaque état a des fenêtres temporelles non chevauchantes afin que les requêtes
    # à différents moments isolent le comportement par état (et non l'union des chevauchements).
    #
    # Exemple de chronologie :
    #   now-4h [-----zero-----] now-3h
    #   now-2h [-----partial-----] now-1h
    #   now-30m [-----full-----] now+30m
    #   now-6h [-----expired-----] now-5h (déjà passé au moment de la requête "now")
    #
    # Les tests interrogent à différents moments pour isoler les modèles de chaque état.

    now = datetime.now(timezone.utc)

    states = {
        "zero": {
            "model_allocation": [],
            "start_time": now - timedelta(hours=4),
            "end_time": now - timedelta(hours=3),
            "query_timestamp": now - timedelta(hours=3, minutes=30),  # Within [start, end)
            "label": "Zero models allocated"
        },
        "partial": {
            "model_allocation": models_by_type["text"],  # Only text models
            "start_time": now - timedelta(hours=2),
            "end_time": now - timedelta(hours=1),
            "query_timestamp": now - timedelta(hours=1, minutes=30),  # Within [start, end)
            "label": "Partial allocation (text only)"
        },
        "full": {
            "model_allocation": models_by_type["text"] + models_by_type["image"] + models_by_type["video"],
            "start_time": now - timedelta(minutes=30),
            "end_time": now + timedelta(minutes=30),
            "query_timestamp": now,  # Within [start, end), "current" session
            "label": "Full allocation (text + image + video)"
        },
        "expired": {
            "model_allocation": models_by_type["image"] + models_by_type["video"],
            "start_time": now - timedelta(hours=6),
            "end_time": now - timedelta(hours=5),  # Expired: end < now
            "query_timestamp": now - timedelta(hours=4, minutes=30),  # entre la fin de la session expirée (now-5h) et le début de la session zéro (now-4h), en dehors de toutes les fenêtres
            "label": "Expired session (end_time < now)"
        }
    }

    # ========================================================================
    # ÉTAPE 4 : Créer 8 sessions (2 utilisateurs × 4 états)
    # ========================================================================

    sessions = {
        "admin": {},
        "formateur": {},
    }

    for state_name, state_config in states.items():
        # Admin session
        admin_session_doc = {
            "session_name": f"QA_Admin_{state_name.upper()}",
            "description": state_config["label"],
            "start_time": state_config["start_time"],
            "end_time": state_config["end_time"],
            "formateur_id": ObjectId(admin_id),  # Self-formateur pour la simplicité
            "organization_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "model_allocation": state_config["model_allocation"],
            "status": "active",
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.sessions_collection.insert_one(admin_session_doc)
        doc_tracker.track("sessions", result.inserted_id)
        sessions["admin"][state_name] = str(result.inserted_id)

        # Formateur session
        formateur_session_doc = {
            "session_name": f"QA_Formateur_{state_name.upper()}",
            "description": state_config["label"],
            "start_time": state_config["start_time"],
            "end_time": state_config["end_time"],
            "formateur_id": ObjectId(formateur_id),
            "organization_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "model_allocation": state_config["model_allocation"],
            "status": "active",
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.sessions_collection.insert_one(formateur_session_doc)
        doc_tracker.track("sessions", result.inserted_id)
        sessions["formateur"][state_name] = str(result.inserted_id)

    # ========================================================================
    # ÉTAPE 5 : Retourner les données de fixture avec les horodatages de requête pour l'isolation des tests
    # ========================================================================

    # Extraire les horodatages de requête pour chaque état
    query_timestamps = {state_name: state_config["query_timestamp"].isoformat()
                        for state_name, state_config in states.items()}

    return {
        "admin": sessions["admin"],
        "formateur": sessions["formateur"],
        "model_ids": models_by_type,
        "user_ids": {
            "admin": admin_id,
            "formateur": formateur_id,
        },
        "query_timestamps": query_timestamps,  # ISO-8601 strings for each state
    }


@pytest.fixture
def matricule_disambiguation_users(mongo_access, doc_tracker):
    """
    Crée 2 utilisateurs de test avec un nom+prénom identique mais des matricules différents.

    Les deux ont le rôle de Formateur dans la même organisation/groupe, garantissant qu'ils apparaissent dans
    les listes déroulantes et les résultats de recherche pour les tests de différenciation.

    Retourne :
        tuple : (user1_doc, user2_doc) où chacun est le document MongoDB complet
                incluant _id (ObjectId), email, nom, prenom, matricule, etc.
    """

    # ========================================================================
    # ÉTAPE 1 : Créer l'utilisateur 1
    # ========================================================================

    user1_data = {
        "email": "qa.jean.dupont.001@test.com",
        "nom": "Dupont",
        "prenom": "Jean",
        "matricule": "TEST-FO-DUP-001",
        "roles": ["Formateur"],
        "organism_id": ObjectId(ID_ORG_TEST),
        "group_id": ObjectId(ID_GROUPE_TEST),
        "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
        "is_active": True,
        "is_configured": True,
        "created_at": datetime.now(timezone.utc)
    }

    result1 = mongo_access.users_collection.insert_one(user1_data)
    doc_tracker.track("users", result1.inserted_id)
    user1_doc = mongo_access.users_collection.find_one({"_id": result1.inserted_id})

    # ========================================================================
    # ÉTAPE 2 : Créer l'utilisateur 2 (nom identique, matricule différent)
    # ========================================================================

    user2_data = {
        "email": "qa.jean.dupont.002@test.com",
        "nom": "Dupont",
        "prenom": "Jean",
        "matricule": "TEST-FO-DUP-002",
        "roles": ["Formateur"],
        "organism_id": ObjectId(ID_ORG_TEST),
        "group_id": ObjectId(ID_GROUPE_TEST),
        "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
        "is_active": True,
        "is_configured": True,
        "created_at": datetime.now(timezone.utc)
    }

    result2 = mongo_access.users_collection.insert_one(user2_data)
    doc_tracker.track("users", result2.inserted_id)
    user2_doc = mongo_access.users_collection.find_one({"_id": result2.inserted_id})

    # ========================================================================
    # ÉTAPE 3 : Retourner les deux documents
    # ========================================================================

    return (user1_doc, user2_doc)
