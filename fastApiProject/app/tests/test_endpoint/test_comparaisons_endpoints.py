"""Tests de l'endpoint de comparaison de prompts : création, lecture, liste et champs de la réponse."""

import pytest


@pytest.mark.prompts
class TestComparaisonsDePrompts:
    """Tests de comparaison de modèles et de stockage des requêtes."""

    # --- FIXTURES DE SIMULATION ---

    @pytest.fixture(autouse=True)
    def fausses_reponses_ia(self, monkeypatch):
        """Intercepte les appels IA pour éviter les requêtes API externes et les coûts.

        Simule envoyer_edenai_avec_reessai au niveau du module afin d'intercepter tous les
        appels HTTP vers EdenAI avant qu'ils n'aient lieu, ce qui évite les vraies
        requêtes API et la consommation de crédits.
        """

        # Simule la fonction envoyer_edenai_avec_reessai au niveau du module
        # Cela intercepte l'appel HTTP réel effectué dans appeler_modele_via_fabrique
        mock_response = type('MockResponse', (), {
            'status_code': 200,
            'json': lambda self: {
                "openai": {
                    "generated_text": "Réponse simulée d'OpenAI",
                    "status": "success",
                    "usage": {"total_tokens": 10},
                    "cost": 0.0005
                },
                "google": {
                    "generated_text": "Réponse simulée de Google",
                    "status": "success",
                    "cost": 0.0003
                },
                "mistral": {
                    "generated_text": "Réponse simulée de Mistral",
                    "status": "success",
                    "cost": 0.0002
                }
            }
        })()

        async def faux_post_edenai(*args, **kwargs):
            return mock_response

        monkeypatch.setattr(
            "app.connector.eden_client.envoyer_edenai_avec_reessai",
            faux_post_edenai
        )

    # --- FIXTURES UTILITAIRES ---

    @pytest.fixture
    def comparison_id(self, client, entetes_superadmin, suivi_documents, fausses_reponses_ia):
        """Crée une comparaison et la suit pour le nettoyage.

        La fixture fausses_reponses_ia garantit que les appels EdenAI sont simulés
        avant l'exécution de cette fixture, ce qui évite les vrais appels API
        pendant la préparation.
        """
        params = {
            "model_id_1": "gpt-4o-mini",
            "model_id_2": "mistral-small",
            "page": "pytest_cleanup_page"
        }
        form_data = {"user_prompt": "Requête de test pour le nettoyage"}

        response = client.post("/prompts/compare", params=params, data=form_data, headers=entetes_superadmin)
        res_json = response.json()

        if "id" in res_json:
            suivi_documents.suivre_document("prompt", res_json["id"])

        return res_json.get("comparison_id")

    # --- CAS DE TEST ---

    def test_creation_d_une_comparaison_renvoie_201(self, client, entetes_superadmin, suivi_documents, fausses_reponses_ia):
        """Vérifie que la création d'une comparaison renvoie 201 et les données simulées attendues."""
        params = {
            "model_id_1": "gpt-4o-mini",
            "model_id_2": "mistral-small",
            "page": "test_page"
        }
        data = {"user_prompt": "Combien font 2+2 ?"}

        response = client.post("/prompts/compare", params=params, data=data, headers=entetes_superadmin)

        assert response.status_code == 201
        res = response.json()
        assert "comparison_id" in res
        assert len(res["responses"]) == 2
        # Vérifie qu'au moins une réponse contient le texte simulé (non vide)
        found_mock_text = False
        for r in res["responses"]:
            if "Réponse simulée" in str(r.get("generated_response", "")):
                found_mock_text = True
                break
        assert found_mock_text

        suivi_documents.suivre_document("prompt", res["id"])

    def test_lecture_d_une_comparaison_inexistante_renvoie_404(self, client, entetes_superadmin):
        """Vérifie le code 404 pour un UUID inexistant."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = client.get(f"/prompts/comparisons/{fake_id}", headers=entetes_superadmin)
        assert response.status_code == 404

    def test_la_liste_contient_la_comparaison_creee(self, client, entetes_superadmin, comparison_id, fausses_reponses_ia):
        """Vérifie que la liste contient la comparaison que nous venons de créer."""
        response = client.get("/prompts/list_comparisons_user", headers=entetes_superadmin)

        assert response.status_code == 200
        comparisons = response.json()
        assert isinstance(comparisons, list)
        found = False
        for c in comparisons:
            if c["comparison_id"] == comparison_id:
                found = True
                break
        assert found

    def test_les_champs_obligatoires_d_une_comparaison_sont_presents(self, client, entetes_superadmin, comparison_id, fausses_reponses_ia):
        """Vérifie la présence des champs obligatoires dans le schéma."""
        response = client.get(f"/prompts/comparisons/{comparison_id}", headers=entetes_superadmin)
        res = response.json()

        expected = ["comparison_id", "user_prompt", "responses", "total_cost"]
        for field in expected:
            assert field in res
