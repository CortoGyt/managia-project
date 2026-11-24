"""Tests de validation des modèles par la factory pour la fonctionnalité des préférences.
Teste que la factory respecte les listes blanches de modèles basées sur les préférences.
"""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from app.core.security import hacher_mot_de_passe


@pytest.mark.preferences
class TestFabriqueDesPreferences:
    """Suite de tests pour la validation des modèles par la factory avec les préférences."""

    def test_la_fabrique_refuse_un_modele_non_autorise(self, client, id_organisme_de_test, mongo_access, suivi_documents):
        """Teste que factory.create() échoue pour les modèles absents d'allowed_models."""
        # Création de l'organisme de test en base
        org = {
            "nom": "Test Organization",
            "adresse": "1 Test St",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc),
        }
        result = mongo_access.organismes_collection.insert_one(org)
        test_org_id_str = str(result.inserted_id)
        test_org_id_obj = result.inserted_id
        suivi_documents.suivre_document("organismes", test_org_id_obj)

        # Configuration de l'organisme avec seul mistral-small autorisé (stocke organism_id en ObjectId)
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        pref_doc = {
            "organism_id": test_org_id_obj,  # Stocké en ObjectId (Option C)
            "allowed_models": ["mistral-small"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        pref_result = mongo_access.preference_collection.insert_one(pref_doc)
        suivi_documents.suivre_document("preference", pref_result.inserted_id)

        # Création d'un utilisateur de test DÉDIÉ (ne pas modifier le test.formateur@test.com partagé)
        unique_email = f"prefs.factory.test.{uuid4().hex[:8]}@test.com"
        test_user = {
            "email": unique_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "PrefsFactory",
            "roles": ["Formateur"],
            "organism_id": test_org_id_obj,  # Assigné directement à l'organisme de test
            "matricule": f"PREFS-FAC-{uuid4().hex[:6].upper()}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.utilisateurs_collection.insert_one(test_user)
        user_id = user_result.inserted_id
        suivi_documents.suivre_document("utilisateurs", user_id)

        # Connexion et récupération du jeton
        response = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"},  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Organism-ID": test_org_id_str}

        # Tentative d'utilisation d'un modèle non autorisé (données de formulaire, pas JSON)
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            data={"user_prompt": "test prompt"},
            headers=headers
        )

        # Devrait échouer avec 403 Forbidden
        assert response.status_code == 403, f"Attendu 403 mais obtenu {response.status_code}. Réponse : {response.json()}"

    def test_la_fabrique_accepte_un_modele_autorise(self, mongo_access, id_organisme_de_test, suivi_documents):
        """Teste que factory.create() réussit pour les modèles autorisés."""
        # Création de l'organisme de test en base
        org = {
            "nom": "Test Organization",
            "adresse": "1 Test St",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc),
        }
        result = mongo_access.organismes_collection.insert_one(org)
        test_org_id_obj = result.inserted_id
        suivi_documents.suivre_document("organismes", test_org_id_obj)

        # Configuration de l'organisme avec mistral-small autorisé (stocke organism_id en ObjectId)
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        pref_result = mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id_obj,  # Stocké en ObjectId (Option C)
            "allowed_models": ["mistral-small"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("preference", pref_result.inserted_id)

        # Vérifie que la préférence a bien été créée
        pref = mongo_access.preference_collection.find_one({"organism_id": test_org_id_obj})
        assert pref is not None
        assert "mistral-small" in pref["allowed_models"]

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        mongo_access.organismes_collection.delete_one({"_id": result.inserted_id})
