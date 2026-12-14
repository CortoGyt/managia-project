"""Tests des endpoints de prompts : validation, création, liste et suppression."""

from unittest.mock import patch

import pytest


def _identifiants_de_la_liste(client, entetes):
    response = client.get("/prompts/list_prompt_user", headers=entetes)
    assert response.status_code == 200
    identifiants = []
    for prompt in response.json():
        identifiants.append(prompt["id"])
    return identifiants


@pytest.mark.prompts
class TestEndpointsDesPrompts:
    """Tests du cycle de vie des prompts : création, liste et suppression."""

    def test_creation_de_prompt_refusee_si_le_contenu_est_vide(self, client, entetes_superadmin):
        """Un prompt vide est refusé par la validation du formulaire (422)."""
        resp = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            data={"user_prompt": ""},
            headers=entetes_superadmin
        )
        assert resp.status_code == 422

    def test_cycle_creation_liste_suppression_d_un_prompt(self, client, entetes_superadmin, suivi_documents):
        """
        Le prompt créé apparaît dans la liste de l'utilisateur, puis en disparaît après suppression.
        L'appel à l'API IA externe est simulé.
        """
        mock_eden_res = {
            "result": "Mocked AI Response",
            "cost": 0.001,
            "provider": "openai"
        }

        # 1. Création
        with patch("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", return_value=mock_eden_res):
            create_resp = client.post(
                "/prompts/create_prompt/gpt-4o-mini?page=test",
                data={"user_prompt": "Hello AI"},
                headers=entetes_superadmin
            )
        assert create_resp.status_code == 201
        prompt_id = create_resp.json()["id"]
        suivi_documents.suivre_document("prompt", prompt_id)
        assert create_resp.json()["user_prompt"] == "Hello AI"

        # 2. Présent dans la liste de l'utilisateur
        assert prompt_id in _identifiants_de_la_liste(client, entetes_superadmin)

        # 3. Suppression, puis absent de la liste
        del_resp = client.delete(f"/prompts/delete/{prompt_id}", headers=entetes_superadmin)
        assert del_resp.status_code == 200
        assert prompt_id not in _identifiants_de_la_liste(client, entetes_superadmin)
