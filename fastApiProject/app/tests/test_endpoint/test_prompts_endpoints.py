"""Tests des endpoints de prompts : création, validation, cycle de vie, liste."""

from unittest.mock import patch

import pytest


@pytest.mark.prompts
class TestEndpointsDesPrompts:
    """Tests du cycle de vie des requêtes : création, récupération et suppression."""

    def test_creation_de_prompt_refusee_sans_jeton(self, client):
        """Vérifie le code 401/403 quand aucun jeton n'est fourni."""
        model_id = "gpt-4o-mini"
        payload = {"user_prompt": "What is machine learning?"}

        # Test sans en-têtes (données de formulaire)
        resp = client.post(f"/prompts/create_prompt/{model_id}?page=test", data=payload)
        assert resp.status_code in [401, 403]

    def test_creation_de_prompt_refusee_si_le_contenu_est_vide(self, client, entetes_superadmin):
        """Vérifie l'erreur de validation (422) pour une requête vide."""
        model_id = "gpt-4o-mini"

        # Envoi d'une chaîne vide (données de formulaire)
        resp = client.post(
            f"/prompts/create_prompt/{model_id}?page=test",
            data={"user_prompt": ""},
            headers=entetes_superadmin
        )
        assert resp.status_code in [400, 422]

    def test_cycle_creation_lecture_modification_suppression_d_un_prompt(self, client, entetes_superadmin, suivi_documents):
        """
        Cycle CRUD complet : Création -> Lecture -> Mise à jour -> Suppression.
        Utilise des mocks pour éviter les appels réels à l'API IA externe.
        """
        model_id = "gpt-4o-mini"

        mock_eden_res = {
            "result": "Mocked AI Response",
            "cost": 0.001,
            "provider": "openai"
        }

        # 1. CRÉATION
        with patch("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", return_value=mock_eden_res):
            create_resp = client.post(
                f"/prompts/create_prompt/{model_id}?page=test",
                data={"user_prompt": "Hello AI"},
                headers=entetes_superadmin
            )
            assert create_resp.status_code == 201
            prompt_data = create_resp.json()
            prompt_id = prompt_data["id"]

            # Suivi pour le nettoyage en cas d'échec du test en cours de route
            suivi_documents.suivre_document("prompt", prompt_id)

        # ------------------------

        # 2. LECTURE (unique)
        get_resp = client.get(f"/prompts/get/{prompt_id}", headers=entetes_superadmin)
        # Affichage de débogage au cas où l'échec persiste dans les logs CI
        if get_resp.status_code == 404:
            print(f"\nDEBUG : requête {prompt_id} introuvable immédiatement après sa création.")
        assert get_resp.status_code == 200
        assert get_resp.json()["user_prompt"] == "Hello AI"

        # 3. MISE À JOUR
        update_payload = {
            "user_prompt": "Updated Prompt",
            "generated_response": "Manual Answer"
        }
        put_resp = client.put(f"/prompts/update/{prompt_id}", json=update_payload, headers=entetes_superadmin)
        assert put_resp.status_code == 200
        assert put_resp.json()["user_prompt"] == "Updated Prompt"

        # 4. SUPPRESSION
        del_resp = client.delete(f"/prompts/delete/{prompt_id}", headers=entetes_superadmin)
        assert del_resp.status_code == 200

        # 5. VÉRIFICATION DU 404
        verify_resp = client.get(f"/prompts/get/{prompt_id}", headers=entetes_superadmin)
        assert verify_resp.status_code == 404

    def test_la_liste_des_prompts_de_l_utilisateur_est_une_liste(self, client, entetes_superadmin):
        """Vérifie que l'endpoint de liste renvoie bien une liste."""
        response = client.get("/prompts/list_prompt_user", headers=entetes_superadmin)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
