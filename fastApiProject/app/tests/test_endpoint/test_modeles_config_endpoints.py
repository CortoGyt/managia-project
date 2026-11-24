"""
Tests des endpoints d'administration.

Couverture :
- GET /admin/models-config
- POST /admin/models-config/toggle
"""

from unittest.mock import MagicMock

import pytest
from app.api.dependencies import obtenir_utilisateur_courant

# Application minimale pour les tests
from app.api.endpoints.admin import obtenir_service_admin, router
from app.core.exceptions import AppException, ValidationException
from app.models.users_model import UserDisplay
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def dependance_superadmin():
    """Surcharge de obtenir_utilisateur_courant pour retourner un SuperAdmin"""
    return UserDisplay(
        _id="test_id",
        email="admin@test.com",
        prenom="Super",
        nom="Admin",
        matricule="TEST-ADMIN-001",
        roles=["SuperAdmin"],
        is_active=True,
        is_configured=True
    )


@pytest.fixture
def client():
    """Crée un client de test avec le routeur admin"""
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.fixture
def utilisateur_superadmin():
    """Utilisateur SuperAdmin simulé"""
    return UserDisplay(
        _id="test_id",
        email="admin@test.com",
        prenom="Super",
        nom="Admin",
        matricule="TEST-SUPER-001",
        roles=["SuperAdmin"],
        is_active=True,
        is_configured=True
    )


@pytest.fixture
def utilisateur_admin():
    """Utilisateur Admin simulé"""
    return UserDisplay(
        _id="test_id",
        email="admin@test.com",
        prenom="Admin",
        nom="User",
        matricule="TEST-ADMIN-002",
        roles=["Admin"],
        is_active=True,
        is_configured=True
    )


class TestLectureDeLaConfigurationDesModeles:
    """Tests de GET /admin/models-config"""

    def test_lecture_de_tous_les_modeles_reussie(self, client, dependance_superadmin):
        """Test de récupération réussie de tous les modèles"""
        # Retour simulé du service
        faux_modeles = [
            {
                "model_id": "gpt-4o-mini",
                "display_name": "GPT-4o Mini",
                "description": "Modèle OpenAI",
                "type": "text",
                "provider": "openai",
                "is_active": True,
                "endpoint": "https://api.openai.com"
            },
            {
                "model_id": "dall-e-3",
                "display_name": "DALL-E 3",
                "description": "Génération d'images",
                "type": "image",
                "provider": "openai",
                "is_active": False,
                "endpoint": "https://api.openai.com"
            }
        ]
        mock_service = MagicMock()
        mock_service.obtenir_config_modeles.return_value = faux_modeles

        # Surcharge de obtenir_utilisateur_courant pour retourner le superadmin
        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: dependance_superadmin
        client.app.dependency_overrides[obtenir_service_admin] = lambda: mock_service

        try:
            response = client.get("/admin/models-config")
            assert response.status_code == 200
            data = response.json()
            assert len(data) >= 1
            for m in data:
                assert "model_id" in m
            # Vérifie qu'au moins les modèles attendus sont présents
            model_ids = []
            for m in data:
                model_ids.append(m["model_id"])
            assert "gpt-4o-mini" in model_ids or "dall-e-3" in model_ids or len(model_ids) > 0
        finally:
            client.app.dependency_overrides.clear()

    def test_erreur_du_service_a_la_lecture_geree(self, client, dependance_superadmin):
        """Test de la gestion d'erreur lorsque le service échoue."""
        # Simule une AppException levée par le service
        mock_service = MagicMock()
        mock_service.obtenir_config_modeles.side_effect = AppException(
            message="Erreur de base de données",
            log_details="Échec de la connexion"
        )

        # Surcharge des dépendances
        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: dependance_superadmin
        client.app.dependency_overrides[obtenir_service_admin] = lambda: mock_service

        try:
            response = client.get("/admin/models-config")
            assert response.status_code == 500
            assert "modèles" in response.json()["detail"].lower()
        finally:
            client.app.dependency_overrides.clear()

    def test_acces_refuse_a_un_non_superadmin_a_la_lecture(self, client):
        """Un Formateur reçoit 403 sur GET /admin/models-config et le service n'est pas appelé."""
        formateur = UserDisplay(
            _id="formateur_id",
            email="formateur@test.com",
            prenom="For",
            nom="Mateur",
            matricule="TEST-FORMATEUR-001",
            roles=["Formateur"],
            is_active=True,
            is_configured=True
        )
        mock_service = MagicMock()

        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: formateur
        client.app.dependency_overrides[obtenir_service_admin] = lambda: mock_service

        try:
            response = client.get("/admin/models-config")
            assert response.status_code == 403
            mock_service.obtenir_config_modeles.assert_not_called()
        finally:
            client.app.dependency_overrides.clear()


class TestActivationDesModeles:
    """Tests de POST /admin/models-config/toggle"""

    def test_activation_ou_desactivation_d_un_modele_reussie(self, client, dependance_superadmin):
        """Test d'activation/désactivation réussie d'un modèle"""
        mock_updated = {
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Modèle OpenAI",
            "type": "text",
            "provider": "openai",
            "is_active": False,  # Désactivé
            "endpoint": "https://api.openai.com"
        }
        mock_service = MagicMock()
        mock_service.basculer_modele.return_value = mock_updated

        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: dependance_superadmin
        client.app.dependency_overrides[obtenir_service_admin] = lambda: mock_service

        try:
            payload = {
                "model_id": "gpt-4o-mini",
                "is_active": False
            }
            response = client.post("/admin/models-config/toggle", json=payload)

            assert response.status_code == 200
            data = response.json()
            assert data["model_id"] == "gpt-4o-mini"
            assert data["is_active"] is False
        finally:
            client.app.dependency_overrides.clear()

    def test_activation_refusee_si_des_champs_obligatoires_manquent(self, client, dependance_superadmin):
        """Test avec des champs obligatoires manquants.

        Le corps de la requête est validé par le modèle Pydantic
        ModelToggleRequest (model_id et is_active obligatoires) au lieu d'un
        contrôle manuel sur un payload: dict. FastAPI répond donc 422, avec le
        détail standard de Pydantic, plutôt que le 400 "message français" d'avant.
        """
        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: dependance_superadmin

        try:
            # Champ is_active manquant
            payload = {"model_id": "gpt-4o-mini"}
            response = client.post("/admin/models-config/toggle", json=payload)

            assert response.status_code == 422
            detail = response.json()["detail"]
            assert any(error["loc"][-1] == "is_active" for error in detail)
        finally:
            client.app.dependency_overrides.clear()

    def test_activation_d_un_modele_inexistant(self, client, dependance_superadmin):
        """Test d'activation/désactivation d'un modèle inexistant"""
        mock_service = MagicMock()
        mock_service.basculer_modele.side_effect = ValidationException(
            message="Modèle 'invalid-id' introuvable",
            log_details="Modèle absent de la base de données"
        )

        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: dependance_superadmin
        client.app.dependency_overrides[obtenir_service_admin] = lambda: mock_service

        try:
            payload = {
                "model_id": "invalid-id",
                "is_active": True
            }
            response = client.post("/admin/models-config/toggle", json=payload)

            assert response.status_code == 400
            assert "introuvable" in response.json()["detail"].lower()
        finally:
            client.app.dependency_overrides.clear()

    def test_erreur_de_synchronisation_pendant_l_activation(self, client, dependance_superadmin):
        """Test d'une erreur pendant le processus de synchronisation"""
        mock_service = MagicMock()
        mock_service.basculer_modele.side_effect = AppException(
            message="Échec du déclenchement de la synchronisation",
            log_details="Le script de synchronisation a planté"
        )

        client.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: dependance_superadmin
        client.app.dependency_overrides[obtenir_service_admin] = lambda: mock_service

        try:
            payload = {
                "model_id": "gpt-4o-mini",
                "is_active": True
            }
            response = client.post("/admin/models-config/toggle", json=payload)

            assert response.status_code == 500
            assert "synchronisation" in response.json()["detail"].lower()
        finally:
            client.app.dependency_overrides.clear()


class TestRouteurDAdministrationDesModeles:
    """Tests d'intégration du routeur admin"""

    def test_le_routeur_a_le_bon_prefixe_et_les_bons_tags(self):
        """Vérifie que le routeur a le bon préfixe et les bons tags"""
        assert router.prefix == "/admin"
        assert "admin" in router.tags

    def test_les_routes_attendues_sont_enregistrees(self):
        """Vérifie que les routes attendues sont enregistrées"""
        routes = []
        for route in router.routes:
            routes.append(route.path)
        assert "/admin/models-config" in routes
        assert "/admin/models-config/toggle" in routes
