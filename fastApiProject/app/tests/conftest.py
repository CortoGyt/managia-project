"""
Configuration Pytest et fixtures partagées pour les tests API.
Optimisé pour la vitesse et une authentification fiable en environnements CI.
"""

import pytest
import os
import time
from datetime import datetime, timedelta
from starlette.testclient import TestClient
from bson import ObjectId
import sys
from typing import Dict, List

# Use absolute imports for compatibility
from fastApiProject.main import app
from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.core.security import hash_password

# Constantes pour des tests cohérents
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()

# ============================================================================
# SUIVI DES DOCUMENTS (CLEANUP)
# ============================================================================

class SuiviDocuments:
    def __init__(self):
        self.docs_suivis: Dict[str, List[ObjectId]] = {}
    
    def suivre(self, nom_collection: str, doc_id: ObjectId) -> None:
        if nom_collection not in self.docs_suivis:
            self.docs_suivis[nom_collection] = []
        if doc_id not in self.docs_suivis[nom_collection]:
            self.docs_suivis[nom_collection].append(doc_id)
    
    def nettoyage(self, mongo_access: MongoAccess) -> None:
        for nom_collection, ids_docs in self.docs_suivis.items():
            if not ids_docs: 
                continue
            collection = getattr(mongo_access, f"{nom_collection}_collection", None)
            if collection is not None:
                collection.delete_many({"_id": {"$in": [ObjectId(id_str) for id_str in ids_docs]}})
        self.docs_suivis.clear()

# ============================================================================
# FIXTURES À PORTÉE DE SESSION (Exécutées UNE FOIS par session)
# ============================================================================

@pytest.fixture(scope="session")
def mongo_access_session():
    """Accès Mongo partagé pour la configuration au niveau session."""
    return MongoAccess()

@pytest.fixture(scope="session", autouse=True)
def configuration_utilisateurs_test(mongo_access_session):
    """Crée les 4 utilisateurs de test au début de la session."""
    mongo = mongo_access_session
    
    # Only delete test users by email to avoid erasing real users
    test_emails = [
        "test.superadmin@test.com",
        "test.admin@test.com",
        "test.formateur@test.com",
        "test.forme@test.com"
    ]
    mongo_access_session.users_collection.delete_many({"email": {"$in": test_emails}})

    utilisateurs_test = [
        {"email": "test.superadmin@test.com", "roles": ["SuperAdmin"]},
        {"email": "test.admin@test.com", "roles": ["Admin"]},
        {"email": "test.formateur@test.com", "roles": ["Formateur"], "group_id": ID_GROUPE_TEST},
        {"email": "test.forme@test.com", "roles": ["Formé"], "group_id": ID_GROUPE_TEST},
    ]
    
    utilisateurs_crees = {}
    for utilisateur in utilisateurs_test:
        donnees_utilisateur = {
            "email": utilisateur["email"],
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "roles": utilisateur["roles"],
            # Ensure organism_id is always a string for API compatibility
            "organism_id": str(ID_ORG_TEST),
            "created_at": datetime.utcnow()
        }
        if "group_id" in utilisateur:
            donnees_utilisateur["group_id"] = utilisateur["group_id"]

        # Ensure no old user with same email remains
        mongo.users_collection.delete_many({"email": utilisateur["email"]})
        mongo.users_collection.insert_one(donnees_utilisateur)
        db_user = mongo.users_collection.find_one({"email": utilisateur["email"]})
        utilisateurs_crees[utilisateur["roles"][0].lower()] = db_user
    
    return utilisateurs_crees

@pytest.fixture(scope="session")
def client():
    return TestClient(app)

@pytest.fixture(scope="session")
def login_tokens(client, configuration_utilisateurs_test):
    """Connecte tous les utilisateurs une fois. Réduit drastiquement le temps de test."""
    tokens = {}
    for role_key, utilisateur in configuration_utilisateurs_test.items():
        # Mapping du nom de rôle vers vos clés login_tokens
        cle = "student" if role_key == "formé" else role_key
        
        reponse = client.post(
            "/login/token",
            data={"username": utilisateur["email"], "password": "testtest"}
        )
        if reponse.status_code == 200:
            tokens[cle] = reponse.json()["access_token"]
    return tokens

@pytest.fixture
def donnees_superadmin():
    """Fournit les identifiants du superadmin par défaut."""
    return {
        "email": "test.superadmin@test.com",
        "password": "testtest"
    }

@pytest.fixture
def donnees_formateur():
    """Fournit les identifiants d'un formateur par défaut."""
    return {
        "email": "test.formateur@test.com",
        "password": "testtest"
    }

@pytest.fixture
def exemple_commentaire_test():
    """Fournit les données pour les tests de commentaires (Clés API Françaises)."""
    return {
        "titre": "Commentaire de Test",
        "rating": 5,
        "contenu": "Ceci est un commentaire de test",
        "page_id": "test-page-123"
    }

# ============================================================================
# FIXTURES À PORTÉE DE FONCTION (Exécutées pour CHAQUE test)
# ============================================================================

@pytest.fixture(scope="function")
def mongo_access():
    return MongoAccess()

@pytest.fixture(scope="function")
def doc_tracker():
    return SuiviDocuments()

@pytest.fixture(autouse=True)
def nettoyage_apres_test(mongo_access, doc_tracker):
    yield
    doc_tracker.nettoyage(mongo_access)

# ============================================================================
# FIXTURES D'AIDE (HELPERS)
# ============================================================================

@pytest.fixture
def headers_superadmin(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}

@pytest.fixture
def exemple_donnees_prompt():
    return {
        "user_prompt": "Qu'est-ce que le machine learning ?",
        "answer": "Le machine learning est...",
        "is_active": True,
        "model_used": "gpt-4o-mini"
    }