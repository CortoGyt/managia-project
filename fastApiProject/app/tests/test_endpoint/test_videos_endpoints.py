"""Tests des endpoints de vidéos : génération par un Formateur dans sa session, suppression."""

from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId


@pytest.mark.videos
class TestParcoursDesVideos:
    """Tests de génération et de suppression de vidéo, avec le fournisseur simulé."""

    @pytest.fixture(autouse=True)
    def faux_services_video(self, monkeypatch):
        """Simule la requête initiale, l'attente asynchrone et la factory de modèle."""
        async def faux_appel(*args, **kwargs):
            return {"public_id": "mock_vid_123", "cost": 0.0}

        async def faux_attente(*args, **kwargs):
            return "https://example.com/demo.mp4", 0.10

        class DummyModel:
            model = "dummy"
            provider = "dummy"

        async def faux_creer_fabrique(self, model_id):
            return DummyModel()

        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique",
            faux_appel
        )
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.attendre_video",
            faux_attente
        )
        monkeypatch.setattr(
            "app.factory.domain.factory.ai_model_factory.AIModelFactory.create",
            faux_creer_fabrique
        )

    def test_envoi_d_une_video_enregistre_un_document_en_base(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Test d'envoi d'une vidéo et de suivi de l'enregistrement en base."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        # Préparation : récupère l'ID et l'organisme de l'utilisateur formateur depuis la base pour créer la session
        utilisateur_formateur = mongo_access.utilisateurs_collection.find_one({"email": "test.formateur@test.com"})
        assert utilisateur_formateur is not None, "Utilisateur de test test.formateur@test.com introuvable"
        formateur_id = utilisateur_formateur["_id"]
        formateur_org_id = utilisateur_formateur["organism_id"]

        # Création d'un groupe de test avec le formateur comme membre
        group = mongo_access.groupe_collection.insert_one({
            "name": "Test Group Videos",
            "organism_id": formateur_org_id,
            "membres": [str(formateur_id)],
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("groupe", group.inserted_id)

        # Création d'une session avec amazon-nova-reel-1-0 dans model_allocation
        now = datetime.now(timezone.utc)
        session = mongo_access.sessions_collection.insert_one({
            "name": "Test Session Videos",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group.inserted_id,
            "organization_id": formateur_org_id,
            "model_allocation": ["amazon-nova-reel-1-0"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("sessions", session.inserted_id)

        payload = {
            "prompt": "A test video prompt",
            "model_id": "amazon-nova-reel-1-0"  # Utilise un model_id existant dans la configuration
        }
        response = client.post("/videos/generate-video/", json=payload, headers=headers)

        assert response.status_code == 200, response.text
        data = response.json()
        video_id = data.get("id") or data.get("_id")
        suivi_documents.suivre_document("video", video_id)

        video = mongo_access.video_collection.find_one({"_id": ObjectId(video_id)})
        assert video is not None
        assert video["user_email"] == "test.formateur@test.com"
        assert video["prompt"] == "A test video prompt"

    def test_suppression_d_une_video(self, client, tokens_de_connexion, mongo_access, formateur_credentials, suivi_documents):
        """Insère manuellement un document vidéo et teste sa suppression."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        # Insère dans la bonne collection en utilisant l'email de l'utilisateur de test
        test_doc = {
            "filename": "cleanup_test.mp4",
            "user_email": formateur_credentials["email"].lower(),
            "prompt": "Test delete video",
            "video_url": "PENDING",
            "public_id": "mock_vid_123",
            "cost": 0.0,
            "tokens_in": 5,
            "modelused": "video-model-1",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }

        result = mongo_access.video_collection.insert_one(test_doc)
        video_id = str(result.inserted_id)
        suivi_documents.suivre_document("video", result.inserted_id)

        response = client.delete(f"/videos/delete-video/{video_id}", headers=headers)
        assert response.status_code == 200, response.text
        assert mongo_access.video_collection.find_one({"_id": result.inserted_id}) is None
