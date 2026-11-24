"""Tests d'intégration : chaque appel à un modèle écrit sa ligne dans le registre de consommation.

EdenAI est simulé. Le coût simulé est de 0,0005 USD par appel texte, soit 500 micro-dollars.
"""

import pytest
from app.tests.conftest import ID_ORG_TEST
from fastapi import HTTPException

COUT_SIMULE_MICROS = 500


@pytest.fixture
def eden_texte(monkeypatch):
    """Simule la réponse HTTP d'EdenAI pour les modèles de texte (même JSON quel que soit le fournisseur)."""
    reponse = type("ReponseSimulee", (), {
        "status_code": 200,
        "json": lambda self: {
            "openai": {"generated_text": "Réponse simulée", "status": "success", "cost": 0.0005},
            "mistral": {"generated_text": "Réponse simulée", "status": "success", "cost": 0.0005},
        },
    })()

    async def faux_post(*args, **kwargs):
        return reponse

    monkeypatch.setattr("app.connector.eden_client.envoyer_edenai_avec_reessai", faux_post)


def suivre(suivi_documents, mongo_access, **filtre):
    """Enregistre les lignes du registre correspondant au filtre pour le nettoyage."""
    lignes = list(mongo_access.consommation_collection.find(filtre))
    for ligne in lignes:
        suivi_documents.suivre_document("consommation", ligne["_id"])
    return lignes


class TestEcrituresTexte:

    def test_un_prompt_ecrit_une_ligne_imputee_a_l_organisme(
        self, client, entetes_admin, mongo_access, suivi_documents, eden_texte
    ):
        reponse = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test_registre",
            data={"user_prompt": "Bonjour"}, headers=entetes_admin,
        )
        assert reponse.status_code == 201, reponse.text
        prompt_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("prompt", prompt_id)

        lignes = suivre(suivi_documents, mongo_access, ref_id=prompt_id)
        assert len(lignes) == 1
        ligne = lignes[0]
        assert ligne["organism_id"] == str(ID_ORG_TEST)
        assert ligne["user_email"] == "test.admin@test.com"
        assert ligne["type"] == "text"
        assert ligne["modelused"] == "gpt-4o-mini"
        assert ligne["statut"] == "finalisee"
        assert ligne["cout_statut"] == "fourni"
        assert ligne["cost_usd_micros"] == COUT_SIMULE_MICROS
        assert ligne["ref_collection"] == "prompt_db"
        assert ligne["tokens_in"] > 0

    def test_supprimer_le_prompt_ne_supprime_pas_la_ligne(
        self, client, entetes_admin, mongo_access, suivi_documents, eden_texte
    ):
        reponse = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test_registre",
            data={"user_prompt": "À supprimer"}, headers=entetes_admin,
        )
        prompt_id = reponse.json().get("id") or reponse.json().get("_id")
        suivre(suivi_documents, mongo_access, ref_id=prompt_id)

        suppression = client.delete(f"/prompts/delete/{prompt_id}", headers=entetes_admin)
        assert suppression.status_code == 200, suppression.text

        lignes = list(mongo_access.consommation_collection.find({"ref_id": prompt_id}))
        assert len(lignes) == 1
        assert lignes[0]["cost_usd_micros"] == COUT_SIMULE_MICROS

    def test_superadmin_sans_organisme_ecrit_une_ligne_sans_organisme(
        self, client, entetes_superadmin, mongo_access, suivi_documents, eden_texte
    ):
        reponse = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test_registre",
            data={"user_prompt": "Bonjour"}, headers=entetes_superadmin,
        )
        assert reponse.status_code == 201, reponse.text
        prompt_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("prompt", prompt_id)

        lignes = suivre(suivi_documents, mongo_access, ref_id=prompt_id)
        assert len(lignes) == 1
        assert lignes[0]["organism_id"] is None

    def test_cout_absent_de_la_reponse_est_signale_manquant(
        self, client, entetes_admin, mongo_access, suivi_documents, monkeypatch
    ):
        async def appel_sans_cout(self, model_instance, prompt):
            return {"generated_response": "Réponse", "cost": 0.0, "cost_found": False}

        monkeypatch.setattr("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", appel_sans_cout)

        reponse = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test_registre",
            data={"user_prompt": "Sans coût"}, headers=entetes_admin,
        )
        prompt_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("prompt", prompt_id)

        lignes = suivre(suivi_documents, mongo_access, ref_id=prompt_id)
        assert len(lignes) == 1
        assert lignes[0]["cout_statut"] == "manquant"
        assert lignes[0]["cost_usd_micros"] is None

    def test_erreur_du_fournisseur_sans_cout_n_ecrit_rien(
        self, client, entetes_admin, mongo_access, suivi_documents, monkeypatch
    ):
        async def appel_en_erreur(self, model_instance, prompt):
            return {"generated_response": "", "cost": 0.0, "cost_found": False, "error": "panne"}

        monkeypatch.setattr("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", appel_en_erreur)
        avant = mongo_access.consommation_collection.count_documents({"user_email": "test.admin@test.com"})

        reponse = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test_registre",
            data={"user_prompt": "En erreur"}, headers=entetes_admin,
        )
        prompt_id = reponse.json().get("id") or reponse.json().get("_id")
        if prompt_id:
            suivi_documents.suivre_document("prompt", prompt_id)

        apres = mongo_access.consommation_collection.count_documents({"user_email": "test.admin@test.com"})
        assert apres == avant


class TestEcrituresComparaison:

    def test_une_comparaison_ecrit_deux_lignes_reliees(
        self, client, entetes_admin, mongo_access, suivi_documents, eden_texte
    ):
        reponse = client.post(
            "/prompts/compare",
            params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test_registre"},
            data={"user_prompt": "Comparer"}, headers=entetes_admin,
        )
        assert reponse.status_code == 201, reponse.text
        comparaison = reponse.json()
        suivi_documents.suivre_document("prompt", comparaison["id"])

        lignes = suivre(suivi_documents, mongo_access, comparison_id=comparaison["comparison_id"])
        assert len(lignes) == 2
        modeles = sorted(ligne["modelused"] for ligne in lignes)
        assert modeles == ["gpt-4o-mini", "mistral-small"]
        for ligne in lignes:
            assert ligne["type"] == "comparison"
            assert ligne["organism_id"] == str(ID_ORG_TEST)
            assert ligne["cost_usd_micros"] == COUT_SIMULE_MICROS
            assert ligne["ref_id"] == comparaison["id"]
        cles = sorted(ligne["request_id"] for ligne in lignes)
        assert cles == [f"{comparaison['comparison_id']}:1", f"{comparaison['comparison_id']}:2"]

    def test_si_un_modele_echoue_l_autre_est_quand_meme_inscrit(
        self, client, entetes_admin, mongo_access, suivi_documents, monkeypatch
    ):
        async def appel_partiel(self, model_instance, prompt):
            if model_instance.model == "mistral-small":
                raise HTTPException(status_code=502, detail="Panne simulée du fournisseur")
            return {"generated_response": "Réponse", "cost": 0.0005, "cost_found": True}

        monkeypatch.setattr("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", appel_partiel)
        collection = mongo_access.consommation_collection
        filtre_gpt = {"type": "comparison", "modelused": "gpt-4o-mini"}
        filtre_mistral = {"type": "comparison", "modelused": "mistral-small"}
        # Le registre n'est jamais vidé et d'autres tests y laissent des lignes : on compare avant et après.
        gpt_avant = collection.count_documents(filtre_gpt)
        mistral_avant = collection.count_documents(filtre_mistral)

        reponse = client.post(
            "/prompts/compare",
            params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test_registre"},
            data={"user_prompt": "Comparer avec panne"}, headers=entetes_admin,
        )

        assert reponse.status_code == 502
        assert collection.count_documents(filtre_gpt) == gpt_avant + 1
        assert collection.count_documents(filtre_mistral) == mistral_avant


class TestEcrituresImage:

    def test_une_image_ecrit_une_ligne(
        self, client, entetes_admin, mongo_access, suivi_documents, monkeypatch
    ):
        async def appel_image(self, model_instance, prompt):
            return {"image_url": "https://example.com/image.png", "cost": 0.02, "cost_found": True}

        monkeypatch.setattr("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", appel_image)

        reponse = client.post(
            "/images/generate-image/",
            json={"prompt": "Un paysage", "model_id": "dall-e-3"}, headers=entetes_admin,
        )
        assert reponse.status_code in [200, 201], reponse.text
        image_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("image", image_id)

        lignes = suivre(suivi_documents, mongo_access, ref_id=image_id)
        assert len(lignes) == 1
        assert lignes[0]["type"] == "image"
        assert lignes[0]["organism_id"] == str(ID_ORG_TEST)
        assert lignes[0]["cost_usd_micros"] == 20_000
        assert lignes[0]["ref_collection"] == "image_db"

    def test_une_image_sans_url_renvoie_503_et_ecrit_le_cout(
        self, client, entetes_admin, mongo_access, suivi_documents, monkeypatch
    ):
        async def appel_sans_url(self, model_instance, prompt):
            return {"image_url": None, "cost": 0.02, "cost_found": True}

        monkeypatch.setattr("app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", appel_sans_url)
        collection = mongo_access.consommation_collection
        filtre = {"user_email": "test.admin@test.com"}
        avant = {ligne["_id"] for ligne in collection.find(filtre)}

        reponse = client.post(
            "/images/generate-image/",
            json={"prompt": "Un paysage", "model_id": "dall-e-3"}, headers=entetes_admin,
        )

        nouvelles = [ligne for ligne in collection.find(filtre) if ligne["_id"] not in avant]
        for ligne in nouvelles:
            suivi_documents.suivre_document("consommation", ligne["_id"])
        assert reponse.status_code == 503, reponse.text
        assert len(nouvelles) == 1
        assert nouvelles[0]["cost_usd_micros"] == 20_000
