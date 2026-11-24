"""Tests des endpoints d'images : génération, liste, suppression, accès sans connexion."""

from datetime import datetime, timedelta, timezone

import pytest


@pytest.mark.images
class TestParcoursDesImages:
    """Tests de génération, récupération et nettoyage des images."""

    @pytest.fixture(autouse=True)
    def faux_service_image(self, monkeypatch):
        """Simule appeler_modele_via_fabrique pour renvoyer une réponse d'image déjà traitée."""
        async def faux_appel(*args, **kwargs):
            return {
                "image_url": "https://example.com/mock_image.png",
                "cost": 0.02
            }

        # On patche la méthode factory car EdenAIClient l'utilise pour tous les appels IA
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique",
            faux_appel
        )

    def test_un_forme_genere_une_image(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Test de génération/envoi d'une image via l'endpoint."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['student']}"}

        # Préparation : récupère l'ID et l'organisme de l'utilisateur élève depuis la base pour créer la session
        student_user = mongo_access.utilisateurs_collection.find_one({"email": "test.forme@test.com"})
        assert student_user is not None, "Utilisateur de test test.forme@test.com introuvable"
        student_id = student_user["_id"]
        student_org_id = student_user["organism_id"]

        # Création d'un groupe de test avec l'élève comme membre
        group = mongo_access.groupe_collection.insert_one({
            "name": "Test Group Images",
            "organism_id": student_org_id,
            "membres": [str(student_id)],
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("groupe", group.inserted_id)

        # Création d'une session avec dall-e-3 dans model_allocation
        now = datetime.now(timezone.utc)
        session = mongo_access.sessions_collection.insert_one({
            "name": "Test Session Images",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group.inserted_id,
            "organization_id": student_org_id,
            "model_allocation": ["dall-e-3"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("sessions", session.inserted_id)

        # Utilise l'endpoint réel de génération d'image avec une charge utile JSON valide
        payload = {
            "prompt": "A futuristic city skyline at sunset",
            "model_id": "dall-e-3"
        }
        response = client.post("/images/generate-image/", json=payload, headers=headers)

        assert response.status_code in [200, 201]
        data = response.json()

        # Extraction de l'ID pour le suivi du nettoyage
        image_id = data.get("id") or data.get("_id")
        assert image_id is not None
        suivi_documents.suivre_document("image", image_id)

    def test_un_utilisateur_lit_la_liste_de_ses_images(self, client, tokens_de_connexion):
        """Vérifie que l'utilisateur peut récupérer la liste de ses images générées."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        response = client.get("/images/user-images/", headers=headers)

        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)

        if len(images) > 0:
            sample = images[0]
            # Vérifie qu'au moins une forme de chemin/URL est présente
            has_path_field = False
            for k in ["url", "image_url", "path"]:
                if k in sample:
                    has_path_field = True
                    break
            assert has_path_field

    def test_suppression_d_une_image_inexistante_renvoie_404(self, client, tokens_de_connexion):
        """Supprimer une image qui n'existe pas renvoie 404."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['student']}"}

        # Utilise une chaîne d'ObjectId MongoDB syntaxiquement valide
        fake_id = "507f1f77bcf86cd799439011"

        response = client.delete(f"/images/delete-image/{fake_id}", headers=headers)

        # L'image n'existe pas : 404 (200 ou 204 seraient anormaux ; 401/403 signaleraient un échec d'authentification)
        assert response.status_code == 404

    def test_galerie_d_images_refusee_sans_connexion(self, client):
        """Vérifie que les invités ne peuvent pas accéder à la galerie d'images."""
        response = client.get("/images/user-images/")
        assert response.status_code == 401
