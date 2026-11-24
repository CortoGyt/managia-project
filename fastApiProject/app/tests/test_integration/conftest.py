"""
fixtures Pytest pour les tests d'intégration.
Les fixtures communes (en-têtes par rôle, usines d'utilisateurs, de groupes et de sessions) sont dans tests/conftest.py.
"""

from datetime import datetime, timedelta, timezone

import pytest
from app.core.security import hacher_mot_de_passe
from bson import ObjectId

# Redéfinir les constantes pour l'indépendance des tests d'intégration
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()


@pytest.fixture
def db_organisme_factory(mongo_access, suivi_documents):
    """Factory pour créer des organismes de test dans MongoDB, automatiquement nettoyés après le test."""
    def _creer_organisme_de_test(nom=None, org_code=None, **kwargs):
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
        suivi_documents.suivre_document("organismes", result.inserted_id)  # Enable auto-nettoyer_documents_suivis!

        # Retourne le document inséré avec ObjectId tel quel
        return mongo_access.organismes_collection.find_one({"_id": result.inserted_id})

    return _creer_organisme_de_test


@pytest.fixture
def donnees_visibilite_qa_session(mongo_access, suivi_documents, tokens_de_connexion):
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

    all_models = list(mongo_access.modeles_config_collection.find({"is_active": True}))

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
            result = mongo_access.modeles_config_collection.insert_one(model)
            suivi_documents.suivre_document("modeles_config", result.inserted_id)
            models_by_type[model["type"]].append(str(result.inserted_id))

    # ========================================================================
    # STEP 2: Obtenir ou créer des utilisateurs de test (admin, formateur)
    # ========================================================================

    # Récupérer l'utilisateur admin de test ou le créer s'il n'existe pas
    utilisateur_admin = mongo_access.utilisateurs_collection.find_one({"email": "test.admin@test.com"})
    if not utilisateur_admin:
        admin_data = {
            "email": "qa-admin-visibility@test.com",
            "nom": "QA",
            "prenom": "Admin",
            "hashed_password": hacher_mot_de_passe("TestPassword123!"),  # pragma: allowlist secret
            "is_active": True,
            "is_configured": True,
            "roles": ["Admin"],
            "organism_id": ObjectId(ID_ORG_TEST),
            "matricule": "QA-ADMIN-001",
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.utilisateurs_collection.insert_one(admin_data)
        suivi_documents.suivre_document("utilisateurs", result.inserted_id)
        utilisateur_admin = mongo_access.utilisateurs_collection.find_one({"_id": result.inserted_id})

    # Récupérer l'utilisateur formateur de test ou le créer s'il n'existe pas
    utilisateur_formateur = mongo_access.utilisateurs_collection.find_one({"email": "test.formateur@test.com"})
    if not utilisateur_formateur:
        formateur_data = {
            "email": "qa-formateur-visibility@test.com",
            "nom": "QA",
            "prenom": "Formateur",
            "hashed_password": hacher_mot_de_passe("TestPassword123!"),  # pragma: allowlist secret
            "is_active": True,
            "is_configured": True,
            "roles": ["Formateur"],
            "organism_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "matricule": "QA-FORM-001",
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.utilisateurs_collection.insert_one(formateur_data)
        suivi_documents.suivre_document("utilisateurs", result.inserted_id)
        utilisateur_formateur = mongo_access.utilisateurs_collection.find_one({"_id": result.inserted_id})

    admin_id = str(utilisateur_admin["_id"])
    formateur_id = str(utilisateur_formateur["_id"])

    # Ajouter les deux utilisateurs à la liste des membres du groupe pour l'accès aux sessions
    mongo_access.groupe_collection.update_one(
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
        suivi_documents.suivre_document("sessions", result.inserted_id)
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
        suivi_documents.suivre_document("sessions", result.inserted_id)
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
def utilisateurs_homonymes_matricule(mongo_access, suivi_documents):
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
        "hashed_password": hacher_mot_de_passe("TestPassword123!"),  # pragma: allowlist secret
        "is_active": True,
        "is_configured": True,
        "created_at": datetime.now(timezone.utc)
    }

    result1 = mongo_access.utilisateurs_collection.insert_one(user1_data)
    suivi_documents.suivre_document("utilisateurs", result1.inserted_id)
    user1_doc = mongo_access.utilisateurs_collection.find_one({"_id": result1.inserted_id})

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
        "hashed_password": hacher_mot_de_passe("TestPassword123!"),  # pragma: allowlist secret
        "is_active": True,
        "is_configured": True,
        "created_at": datetime.now(timezone.utc)
    }

    result2 = mongo_access.utilisateurs_collection.insert_one(user2_data)
    suivi_documents.suivre_document("utilisateurs", result2.inserted_id)
    user2_doc = mongo_access.utilisateurs_collection.find_one({"_id": result2.inserted_id})

    # ========================================================================
    # ÉTAPE 3 : Retourner les deux documents
    # ========================================================================

    return (user1_doc, user2_doc)
