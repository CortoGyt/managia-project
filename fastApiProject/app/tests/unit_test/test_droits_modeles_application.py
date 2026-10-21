"""
Tests de l'application de validate_model_rights() et de son intégration avec les endpoints de génération.

Couverture des tests :
1. Tests unitaires du comportement de validate_model_rights()
2. Tests d'intégration prouvant que le blocage a lieu AVANT les appels API coûteux (EdenAI, etc.)
3. Vérification que le contournement Admin/SuperAdmin fonctionne de bout en bout
"""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from app.api.dependencies import validate_model_rights
from app.models.users_model import UserDisplay
from fastapi import HTTPException, status

# ============================================================================
# TESTS UNITAIRES POUR validate_model_rights()
# ============================================================================

class TestValidateModelRightsUnit:
    """Tests unitaires de la fonction validate_model_rights()."""

    @pytest.mark.asyncio
    async def test_superadmin_bypass_no_session(self):
        """Le SuperAdmin SANS droits de session devrait contourner le contrôle (pas de 403)."""
        # Préparation : utilisateur SuperAdmin sans droits sur les modèles
        user = UserDisplay(
            id="user123",
            email="admin@test.com",
            roles=["SuperAdmin"],
            organism_id="org123"
        )

        # Simule resolve_model_rights pour renvoyer un ensemble vide (pas d'allocation de session)
        # Note : resolve_model_rights est importé dans dependencies.py, on le patche donc là-bas
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()  # Vide : aucun droit

            # Ne devrait PAS lever d'exception, devrait renvoyer None (contournement réussi)
            result = await validate_model_rights(user, "gpt-4o-mini")
            assert result is None  # Aucune exception levée

    @pytest.mark.asyncio
    async def test_admin_bypass_no_session(self):
        """L'Admin SANS droits de session devrait contourner le contrôle (pas de 403)."""
        user = UserDisplay(
            id="user123",
            email="admin@test.com",
            roles=["Admin"],
            organism_id="org123"
        )

        # Le mock ne devrait même pas être appelé (l'admin contourne avant l'appel à resolve)
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()

            result = await validate_model_rights(user, "gpt-4o-mini")
            assert result is None
            # Confirme que resolve_model_rights n'a PAS été appelé (le contournement a fonctionné)
            mock_resolve.assert_not_called()

    @pytest.mark.asyncio
    async def test_forme_with_model_in_rights(self):
        """Le Formé avec le modèle dans ses droits résolus devrait passer (pas d'exception)."""
        user = UserDisplay(
            id="user456",
            email="forme@test.com",
            roles=["Formé"],
            organism_id="org123"
        )

        # Simule resolve_model_rights pour renvoyer le modèle demandé
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = {"gpt-4o-mini", "claude-3-opus"}

            result = await validate_model_rights(user, "gpt-4o-mini")
            assert result is None  # Aucune exception
            mock_resolve.assert_called_once()

    @pytest.mark.asyncio
    async def test_forme_without_model_in_rights(self):
        """Le Formé sans le modèle dans ses droits résolus devrait lever un 403."""
        user = UserDisplay(
            id="user456",
            email="forme@test.com",
            roles=["Formé"],
            organism_id="org123"
        )

        # Simule resolve_model_rights pour renvoyer des modèles différents (pas celui demandé)
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = {"mistral-small"}  # gpt-4o-mini NON inclus

            with pytest.raises(HTTPException) as exc_info:
                await validate_model_rights(user, "gpt-4o-mini")

            # Vérifie le statut 403 et le message d'erreur en français
            assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
            assert "Vous n'avez pas accès à ce modèle" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_formateur_with_model_in_rights(self):
        """Le Formateur avec le modèle dans ses droits résolus devrait passer."""
        user = UserDisplay(
            id="user789",
            email="formateur@test.com",
            roles=["Formateur"],
            organism_id="org123"
        )

        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = {"dall-e-3", "stable-diffusion-3"}

            result = await validate_model_rights(user, "dall-e-3")
            assert result is None
            mock_resolve.assert_called_once()

    @pytest.mark.asyncio
    async def test_formateur_without_model_in_rights(self):
        """Le Formateur sans le modèle dans ses droits résolus devrait lever un 403."""
        user = UserDisplay(
            id="user789",
            email="formateur@test.com",
            roles=["Formateur"],
            organism_id="org123"
        )

        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()  # Droits vides

            with pytest.raises(HTTPException) as exc_info:
                await validate_model_rights(user, "dall-e-3")

            assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.asyncio
    async def test_forme_with_empty_rights(self):
        """Le Formé SANS droits de session (ensemble vide) devrait lever un 403."""
        user = UserDisplay(
            id="user456",
            email="forme@test.com",
            roles=["Formé"],
            organism_id="org123"
        )

        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()  # Complètement vide

            with pytest.raises(HTTPException) as exc_info:
                await validate_model_rights(user, "gpt-4o-mini")

            assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN


# ============================================================================
# TESTS D'INTÉGRATION : prouver que le blocage a lieu AVANT les appels coûteux
# ============================================================================

class TestModelRightsIntegrationEndpointBlock:
    """Tests d'intégration prouvant que le contrôle des droits sur les modèles bloque avant les appels API coûteux."""

    def test_create_prompt_blocks_restricted_model_before_edenai_call(self, client, mongo_access, doc_tracker):
        """
        Intégration : POST /prompts/create_prompt/{restricted_model} en tant que Formé
        - L'utilisateur a une session avec accès uniquement au modèle A
        - Demande le modèle B (hors allocation)
        - Vérifie : réponse 403
        - Vérifie : le mock EdenAI n'a JAMAIS été appelé (prouve le blocage précoce)
        """
        from datetime import timedelta
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"forme.blocked.{uuid4().hex[:8]}@test.com"

        # Préparation : création de l'utilisateur de test (Formé)
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-BLOCK-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # Création du groupe de test avec le Formé comme membre
        group_doc = {
            "name": "Test Group Block",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        # Création de la session avec le modèle A uniquement (pas le modèle B)
        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Block",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,  # CRITIQUE : utiliser organization_id, pas organism_id
            "model_allocation": ["gpt-4o-mini"],  # Modèle A uniquement
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authentification en tant que Formé via l'endpoint /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        # Simule le client EdenAI pour vérifier s'il est appelé
        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # Demande le modèle B (hors allocation de session)
            response = client.post(
                "/prompts/create_prompt/mistral-small",  # Modèle B (restreint)
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Vérifie : réponse 403
            assert response.status_code == status.HTTP_403_FORBIDDEN, f"Attendu 403, obtenu {response.status_code} : {response.json()}"
            assert "Vous n'avez pas accès" in response.json()["detail"]

            # Vérifie : EdenAI n'a JAMAIS été appelé (le blocage a eu lieu tôt)
            mock_call.assert_not_called()

    def test_create_prompt_allows_allocated_model_and_calls_edenai(self, client, mongo_access, doc_tracker):
        """
        Intégration : POST /prompts/create_prompt/{allocated_model} en tant que Formé
        - L'utilisateur a une session avec accès au modèle A
        - Demande le modèle A (dans l'allocation)
        - Vérifie : succès (2xx)
        - Vérifie : le mock EdenAI A ÉTÉ appelé (prouve l'absence de blocage)
        """
        from datetime import timedelta

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')

        forme_user = {
            "email": "forme.allowed@test.com",
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-ALLOW-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        group_doc = {
            "name": "Test Group Allow",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Allow",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,  # CRITIQUE : utiliser organization_id, pas organism_id
            "model_allocation": ["gpt-4o-mini"],  # Le modèle EST dans l'allocation
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authentification en tant que Formé via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": "forme.allowed@test.com", "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # Demande le modèle A (qui EST dans l'allocation)
            response = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Vérifie : succès (devrait être 201)
            assert response.status_code in [200, 201], f"Attendu 2xx, obtenu {response.status_code} : {response.json()}"

            # Vérifie : EdenAI A ÉTÉ appelé (aucun blocage n'a eu lieu)
            mock_call.assert_called()

    def test_superadmin_bypasses_allocation_check_end_to_end(self, client, mongo_access, doc_tracker):
        """
        Intégration : POST /prompts/create_prompt/{any_model} en tant que SuperAdmin
        - Le SuperAdmin n'a AUCUNE session
        - Demande n'importe quel modèle au niveau de l'organisme
        - Vérifie : succès (pas bloqué par le contrôle d'allocation)
        - Vérifie : EdenAI a été appelé (le contournement a fonctionné)
        """
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"admin.bypass.{uuid4().hex[:8]}@test.com"

        admin_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["SuperAdmin"],
            "organism_id": org_id,
            "prenom": "Super",
            "nom": "Admin",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-ADMIN-BYPASS",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(admin_user)
        doc_tracker.track("users", user_result.inserted_id)

        # Garantit que l'organisme a des préférences avec des modèles autorisés (requis pour le contrôle au niveau organisme)
        # Même si le SuperAdmin contourne les contrôles au niveau utilisateur, le contrôle au niveau organisme s'applique toujours
        pref_doc = {
            "organism_id": org_id,
            "allowed_models": ["gpt-4o-mini", "mistral-small", "dall-e-3"],
            "updated_at": datetime.now(timezone.utc)
        }
        pref_result = mongo_access.preference_collection.update_one(
            {"organism_id": org_id},
            {"$set": pref_doc},
            upsert=True
        )
        doc_tracker.track("preference", pref_result.upserted_id) if pref_result.upserted_id else None

        # AUCUNE session créée pour le SuperAdmin (intentionnel : on teste le contournement de l'allocation au niveau utilisateur)

        # Authentification en tant que SuperAdmin via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # Le SuperAdmin demande un modèle (n'importe lequel de la liste autorisée de l'organisme)
            response = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Vérifie : succès (le contrôle d'allocation au niveau utilisateur a été contourné)
            assert response.status_code in [200, 201], f"Attendu 2xx, obtenu {response.status_code} : {response.json()}"

            # Vérifie : EdenAI a été appelé (contournement confirmé)
            mock_call.assert_called()


# ============================================================================
# TESTS D'INTÉGRATION : endpoint /compare (validation de deux modèles)
# ============================================================================

class TestModelRightsCompareEndpoint:
    """Tests d'intégration pour POST /compare avec validation de deux modèles."""

    def test_compare_blocks_if_first_model_restricted(self, client, mongo_access, doc_tracker):
        """POST /compare bloque si le Formé n'a pas accès à model_id_1."""
        from datetime import timedelta
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"forme.compare1.{uuid4().hex[:8]}@test.com"

        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-CMP1-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        group_doc = {
            "name": "Test Group Compare1",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Compare1",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["mistral-small"],  # Mistral uniquement, pas gpt-4o-mini
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authentification en tant que Formé via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            response = client.post(
                "/prompts/compare",
                params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test"},
                data={"user_prompt": "Compare prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Devrait bloquer car model_id_1 n'est pas dans l'allocation
            assert response.status_code == status.HTTP_403_FORBIDDEN, f"Attendu 403, obtenu {response.status_code} : {response.json()}"

    def test_compare_blocks_if_second_model_restricted(self, client, mongo_access, doc_tracker):
        """POST /compare bloque si le Formé n'a pas accès à model_id_2."""
        from datetime import timedelta
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"forme.compare2.{uuid4().hex[:8]}@test.com"

        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-CMP2-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        group_doc = {
            "name": "Test Group Compare2",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Compare2",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],  # gpt-4o-mini uniquement, pas mistral
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authentification en tant que Formé via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            response = client.post(
                "/prompts/compare",
                params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test"},
                data={"user_prompt": "Compare prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Devrait bloquer car model_id_2 n'est pas dans l'allocation
            assert response.status_code == status.HTTP_403_FORBIDDEN, f"Attendu 403, obtenu {response.status_code} : {response.json()}"
