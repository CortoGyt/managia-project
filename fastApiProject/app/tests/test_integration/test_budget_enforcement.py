"""
Tests d'intégration pour l'application du plafond de budget mensuel.

Ces tests vérifient que :
1. Les utilisateurs ne peuvent pas dépasser leur budget mensuel de 20 €
2. Le code HTTP 402 est renvoyé quand le budget est dépassé
3. EdenAI n'est JAMAIS appelé pour les requêtes qui dépassent le budget
4. Des en-têtes d'avertissement apparaissent à 95 % du budget (mais sous la limite)
5. Les requêtes normales (bien en dessous du budget) fonctionnent sans en-têtes de budget
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from app.api.dependencies import check_budget
from app.core.security import hash_password
from app.models.users_model import UserDisplay
from app.tests.conftest import ID_ORG_TEST
from fastapi import HTTPException, Response

# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def test_user() -> UserDisplay:
    """Crée un objet utilisateur de test."""
    return UserDisplay(
        email="testuser@budget.example",
        organism_id="org123",
        roles=["Formateur"]
    )


@pytest.fixture
def test_user_no_budget() -> UserDisplay:
    """Crée un utilisateur de test sans usage de budget."""
    return UserDisplay(
        email="nobudget@budget.example",
        organism_id="org456",
        roles=["Formateur"]
    )


# ============================================================================
# TESTS UNITAIRES pour la dépendance check_budget
# ============================================================================

@pytest.mark.asyncio
async def test_check_budget_allows_under_limit():
    """Le contrôle de budget doit autoriser la requête quand l'usage est bien en dessous de la limite."""
    test_user = UserDisplay(
        email="under@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # Simule usage_crud pour renvoyer un usage faible
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 5.0,
            "total_requests": 10,
            "details": []
        }

        response = Response()
        result = await check_budget(response, test_user)

        # Doit renvoyer l'utilisateur inchangé
        assert result.email == test_user.email
        # Aucun en-tête d'avertissement ne doit être défini
        assert "X-Budget-Warning" not in response.headers
        assert "X-Budget-Remaining" not in response.headers


@pytest.mark.asyncio
async def test_check_budget_warns_at_95_percent():
    """Le contrôle de budget doit définir des en-têtes d'avertissement à 95 % du plafond."""
    test_user = UserDisplay(
        email="warning@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # 95 % de 20 € = 19,00 €
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 19.0,
            "total_requests": 100,
            "details": []
        }

        response = Response()
        result = await check_budget(response, test_user)

        # Doit renvoyer l'utilisateur
        assert result.email == test_user.email
        # Les en-têtes d'avertissement DOIVENT être définis
        assert response.headers.get("X-Budget-Warning") == "true"
        assert response.headers.get("X-Budget-Remaining") == "1.0"


@pytest.mark.asyncio
async def test_check_budget_blocks_at_limit():
    """Le contrôle de budget doit lever un 402 quand l'usage >= plafond."""
    test_user = UserDisplay(
        email="over@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # Exactement au plafond
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 20.0,
            "total_requests": 200,
            "details": []
        }

        response = Response()
        with pytest.raises(HTTPException) as exc_info:
            await check_budget(response, test_user)

        # Doit être un 402 Payment Required
        assert exc_info.value.status_code == 402
        assert "Budget mensuel dépassé" in exc_info.value.detail
        assert "€20.0" in exc_info.value.detail  # Usage actuel
        assert "€20.0" in exc_info.value.detail  # Plafond


@pytest.mark.asyncio
async def test_check_budget_blocks_over_limit():
    """Le contrôle de budget doit lever un 402 quand l'usage dépasse le plafond."""
    from app.api.dependencies import check_budget
    from fastapi import HTTPException, Response

    test_user = UserDisplay(
        email="overover@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # Au-delà du plafond
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 25.50,
            "total_requests": 250,
            "details": []
        }

        response = Response()
        with pytest.raises(HTTPException) as exc_info:
            await check_budget(response, test_user)

        assert exc_info.value.status_code == 402
        assert "€25.5" in exc_info.value.detail


# ============================================================================
# TESTS D'INTÉGRATION pour les endpoints avec application du budget
# ============================================================================

@pytest.mark.asyncio
async def test_budget_enforcement_blocks_edenai_call_when_over_cap(
    client, mongo_access, doc_tracker
):
    """
    CRITIQUE : lorsque l'utilisateur dépasse le plafond de budget (20 € et plus),
    l'endpoint /create_prompt doit renvoyer 402 SANS appeler EdenAI.

    Ce test vérifie que le contrôle de budget a lieu AVANT l'appel, afin d'éviter
    des frais d'API externe coûteux lorsque l'utilisateur a dépassé son budget.
    """
    from unittest.mock import patch

    # 1. Création d'un utilisateur de test avec des identifiants connus pour l'authentification
    user_email = "budget.over.cap@test.example"
    user_password = "testtest123"  # pragma: allowlist secret
    org_id = ID_ORG_TEST

    user = mongo_access.users_collection.insert_one({
        "email": user_email,
        "hashed_password": hash_password(user_password),
        "nom": "TestUser",
        "prenom": "BudgetOver",
        "roles": ["Formateur"],
        "organism_id": org_id,
        "is_active": True,
        "is_configured": True,
        "matricule": "BUDGET-OVER-001",  # Requis par le modèle User
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("users", user.inserted_id)

    # 2. Nettoie les enregistrements d'usage existants pour cet utilisateur (nettoyage d'exécutions précédentes)
    mongo_access.prompt_db.delete_many({"user_email": user_email})
    mongo_access.image_db.delete_many({"user_email": user_email})
    mongo_access.video_db.delete_many({"user_email": user_email})

    # 3. Connexion de l'utilisateur de test pour obtenir un jeton d'authentification
    login_resp = client.post(
        "/auth/token",
        data={"username": user_email, "password": user_password}
    )
    assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
    auth_token = login_resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 4. Alimente des données d'usage totalisant exactement 20,00 € pour le mois civil en cours
    now = datetime.now(timezone.utc)

    # Insertion d'un usage de requête de 10 €
    prompt_doc = mongo_access.prompt_db.insert_one({
        "user_email": user_email,
        "modelused": "gpt-4",
        "prompt": "test prompt for budget block",
        "generated_response": "response",
        "cost": 10.0,
        "tokens_in": 50,
        "tokens_out": 100,
        "created_at": now,
        "type": "text"
    })
    doc_tracker.track("prompt", prompt_doc.inserted_id)

    # Insertion d'un usage d'image de 10 €
    image_doc = mongo_access.image_db.insert_one({
        "user_email": user_email,
        "modelused": "dall-e-3",
        "cost": 10.0,
        "image_url": "http://example.com/image.png",
        "created_at": now,
        "type": "image"
    })
    doc_tracker.track("image", image_doc.inserted_id)

    # 5. Simule l'appel EdenAI avec un MagicMock pour suivre les invocations
    with patch("app.connector.eden_client.EdenAIClient.call_factory_model") as mock_eden:
        # Configure le mock pour renvoyer une réponse (au cas où il serait appelé malgré tout)
        mock_eden.return_value = {
            "result": "Should not reach here",
            "cost": 0.50,
            "provider": "openai"
        }

        # 6. Envoie une requête authentifiée vers /create_prompt alors que le budget est dépassé
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            headers=auth_headers,
            data={"user_prompt": "This should be blocked by budget check"}
        )

        # 7. ASSERTION CRITIQUE : la réponse doit être 402 Payment Required
        assert response.status_code == 402, (
            f"Attendu 402, obtenu {response.status_code}. "
            f"Réponse : {response.json()}"
        )

        # 8. Vérifie que le corps de la réponse mentionne l'usage réel et le plafond
        resp_json = response.json()
        assert "Budget mensuel dépassé" in resp_json.get("detail", "")
        assert "€20" in resp_json.get("detail", "")  # Doit mentionner le plafond

        # 9. **LE PLUS IMPORTANT** : vérifie qu'EdenAI n'a JAMAIS été appelé
        # Cela prouve que le contrôle de budget a lieu AVANT l'appel externe coûteux
        assert mock_eden.call_count == 0, (
            f"EdenAI ne devrait PAS avoir été appelé lorsque le budget est dépassé, "
            f"mais call_count={mock_eden.call_count}. "
            f"Arguments d'appel : {mock_eden.call_args_list}"
        )


@pytest.mark.asyncio
async def test_budget_enforcement_sets_warning_headers_at_95_percent(
    client, mongo_access, doc_tracker
):
    """
    Lorsque l'utilisateur atteint 95 % du plafond de budget (19 € et plus),
    l'endpoint /create_prompt doit :
    1. Laisser la requête aboutir (réponse 200)
    2. Définir l'en-tête X-Budget-Warning: true
    3. Définir l'en-tête X-Budget-Remaining avec le montant restant correct
    4. EdenAI DOIT être appelé (la requête n'est pas bloquée)
    """
    from unittest.mock import patch

    # 1. Création d'un utilisateur de test avec des identifiants connus
    user_email = "budget.warning@test.example"
    user_password = "testtest456"  # pragma: allowlist secret
    org_id = ID_ORG_TEST

    user = mongo_access.users_collection.insert_one({
        "email": user_email,
        "hashed_password": hash_password(user_password),
        "nom": "TestUser",
        "prenom": "BudgetWarning",
        "roles": ["Formateur"],
        "organism_id": org_id,
        "is_active": True,
        "is_configured": True,
        "matricule": "BUDGET-WARN-001",  # Requis par le modèle User
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("users", user.inserted_id)

    # 2. Nettoie les enregistrements d'usage existants pour cet utilisateur (nettoyage d'exécutions précédentes)
    mongo_access.prompt_db.delete_many({"user_email": user_email})
    mongo_access.image_db.delete_many({"user_email": user_email})
    mongo_access.video_db.delete_many({"user_email": user_email})

    # 3. Connexion de l'utilisateur de test pour obtenir un jeton d'authentification
    login_resp = client.post(
        "/auth/token",
        data={"username": user_email, "password": user_password}
    )
    assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
    auth_token = login_resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 3.5. Création d'un groupe et d'une session de test pour la validation des droits sur les modèles
    user_doc = mongo_access.users_collection.find_one({"email": user_email})
    user_id = user_doc["_id"]

    group = mongo_access.group_collection.insert_one({
        "name": "Test Group Budget Warning",
        "organism_id": org_id,
        "membres": [str(user_id)],
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("group", group.inserted_id)

    now_for_session = datetime.now(timezone.utc)
    session = mongo_access.sessions_collection.insert_one({
        "name": "Test Session Budget Warning",
        "start_time": now_for_session - timedelta(hours=1),
        "end_time": now_for_session + timedelta(hours=1),
        "group_id": group.inserted_id,
        "organization_id": org_id,
        "model_allocation": ["gpt-4o-mini"],
        "status": "À venir",
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("sessions", session.inserted_id)

    # 4. Alimente des données d'usage totalisant 19,00 € (95 % du plafond de 20 €, en zone d'alerte)
    now = datetime.now(timezone.utc)
    prompt_doc = mongo_access.prompt_db.insert_one({
        "user_email": user_email,
        "modelused": "gpt-4",
        "prompt": "test prompt for budget warning",
        "generated_response": "response",
        "cost": 19.0,  # Au seuil de 95 %
        "tokens_in": 50,
        "tokens_out": 100,
        "created_at": now,
        "type": "text"
    })
    doc_tracker.track("prompt", prompt_doc.inserted_id)

    # 5. Simule l'appel EdenAI pour renvoyer une réponse réussie
    # (le budget ne doit pas bloquer cette requête, donc EdenAI DOIT être appelé)
    with patch("app.connector.eden_client.EdenAIClient.call_factory_model") as mock_eden:
        mock_eden.return_value = {
            "result": "Valid AI response",
            "cost": 0.10,
            "provider": "openai"
        }

        # 6. Envoie une requête authentifiée vers /create_prompt au seuil d'avertissement
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            headers=auth_headers,
            data={"user_prompt": "This should succeed with warning headers"}
        )

        # 7. La requête doit RÉUSSIR (200 ou 201), sans être bloquée
        assert response.status_code in [200, 201], (
            f"Attendu 200 ou 201, obtenu {response.status_code}. "
            f"Réponse : {response.json()}"
        )

        # 8. Vérifie la présence des en-têtes d'avertissement
        assert response.headers.get("X-Budget-Warning") == "true", (
            f"L'en-tête X-Budget-Warning devrait valoir 'true', "
            f"obtenu '{response.headers.get('X-Budget-Warning')}'. "
            f"Tous les en-têtes : {dict(response.headers)}"
        )

        # 9. Vérifie que le budget restant est affiché (20 € - 19 € = 1,00 €)
        remaining_str = response.headers.get("X-Budget-Remaining")
        assert remaining_str is not None, (
            f"En-tête X-Budget-Remaining manquant. "
            f"Tous les en-têtes : {dict(response.headers)}"
        )
        remaining = float(remaining_str)
        assert 0.99 <= remaining <= 1.01, (
            f"Le montant restant devrait être d'environ 1,00 € (plafond 20 € - usage 19 €), "
            f"obtenu {remaining}"
        )

        # 10. Vérifie qu'EdenAI A ÉTÉ appelé (la requête n'a pas été bloquée)
        assert mock_eden.call_count >= 1, (
            f"EdenAI aurait dû être appelé au seuil d'avertissement, "
            f"mais call_count={mock_eden.call_count}"
        )


@pytest.mark.asyncio
async def test_budget_enforcement_normal_case_no_headers(
    client, mongo_access, doc_tracker
):
    """
    Lorsque l'utilisateur est bien en dessous du budget (ex. 2 € d'usage sur un
    plafond de 20 €), l'endpoint /create_prompt doit :
    1. Laisser la requête aboutir (réponse 200)
    2. NE définir AUCUN en-tête d'avertissement de budget
    3. EdenAI DOIT être appelé (la requête n'est pas bloquée)
    """
    from unittest.mock import patch

    # 1. Création d'un utilisateur de test avec des identifiants connus
    user_email = "budget.normal@test.example"
    user_password = "testtest789"  # pragma: allowlist secret
    org_id = ID_ORG_TEST

    user = mongo_access.users_collection.insert_one({
        "email": user_email,
        "hashed_password": hash_password(user_password),
        "nom": "TestUser",
        "prenom": "BudgetNormal",
        "roles": ["Formateur"],
        "organism_id": org_id,
        "is_active": True,
        "is_configured": True,
        "matricule": "BUDGET-NORM-001",  # Requis par le modèle User
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("users", user.inserted_id)

    # 2. Nettoie les enregistrements d'usage existants pour cet utilisateur (nettoyage d'exécutions précédentes)
    mongo_access.prompt_db.delete_many({"user_email": user_email})
    mongo_access.image_db.delete_many({"user_email": user_email})
    mongo_access.video_db.delete_many({"user_email": user_email})

    # 3. Connexion de l'utilisateur de test pour obtenir un jeton d'authentification
    login_resp = client.post(
        "/auth/token",
        data={"username": user_email, "password": user_password}
    )
    assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
    auth_token = login_resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 3.5. Création d'un groupe et d'une session de test pour la validation des droits sur les modèles
    user_doc = mongo_access.users_collection.find_one({"email": user_email})
    user_id = user_doc["_id"]

    group = mongo_access.group_collection.insert_one({
        "name": "Test Group Budget Normal",
        "organism_id": org_id,
        "membres": [str(user_id)],
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("group", group.inserted_id)

    now_for_session = datetime.now(timezone.utc)
    session = mongo_access.sessions_collection.insert_one({
        "name": "Test Session Budget Normal",
        "start_time": now_for_session - timedelta(hours=1),
        "end_time": now_for_session + timedelta(hours=1),
        "group_id": group.inserted_id,
        "organization_id": org_id,
        "model_allocation": ["gpt-4o-mini"],
        "status": "À venir",
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("sessions", session.inserted_id)

    # 4. Alimente des données d'usage totalisant 2,00 € (bien en dessous du seuil d'alerte de 19 €)
    now = datetime.now(timezone.utc)
    prompt_doc = mongo_access.prompt_db.insert_one({
        "user_email": user_email,
        "modelused": "gpt-4",
        "prompt": "test prompt for normal budget case",
        "generated_response": "response",
        "cost": 2.0,  # Bien en dessous du budget
        "tokens_in": 50,
        "tokens_out": 100,
        "created_at": now,
        "type": "text"
    })
    doc_tracker.track("prompt", prompt_doc.inserted_id)

    # 5. Simule l'appel EdenAI pour renvoyer une réponse réussie
    # (le budget ne doit pas bloquer cette requête, donc EdenAI DOIT être appelé)
    with patch("app.connector.eden_client.EdenAIClient.call_factory_model") as mock_eden:
        mock_eden.return_value = {
            "result": "Valid AI response",
            "cost": 0.10,
            "provider": "openai"
        }

        # 6. Envoie une requête authentifiée vers /create_prompt avec un usage de budget normal
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            headers=auth_headers,
            data={"user_prompt": "This should succeed with no budget headers"}
        )

        # 7. La requête doit RÉUSSIR (200 ou 201), sans être bloquée
        assert response.status_code in [200, 201], (
            f"Attendu 200 ou 201, obtenu {response.status_code}. "
            f"Réponse : {response.json()}"
        )

        # 8. Vérifie qu'AUCUN en-tête d'avertissement de budget n'est présent
        assert "X-Budget-Warning" not in response.headers, (
            f"L'en-tête X-Budget-Warning ne devrait pas être présent pour un usage normal, "
            f"mais obtenu '{response.headers.get('X-Budget-Warning')}'. "
            f"Tous les en-têtes : {dict(response.headers)}"
        )

        # 9. Vérifie qu'AUCUN en-tête de budget restant n'est présent
        assert "X-Budget-Remaining" not in response.headers, (
            f"L'en-tête X-Budget-Remaining ne devrait pas être présent pour un usage normal, "
            f"mais obtenu '{response.headers.get('X-Budget-Remaining')}'. "
            f"Tous les en-têtes : {dict(response.headers)}"
        )

        # 10. Vérifie qu'EdenAI A ÉTÉ appelé (la requête n'a pas été bloquée)
        assert mock_eden.call_count >= 1, (
            f"EdenAI aurait dû être appelé pour un usage de budget normal, "
            f"mais call_count={mock_eden.call_count}"
        )
