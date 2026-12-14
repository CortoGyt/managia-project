"""
Tests du contrôle d'accès aux prompts, vérifié par verifier_acces_ressource() sur
DELETE /prompts/delete/{id} :
- le propriétaire supprime son propre prompt ;
- l'Admin supprime le prompt d'un utilisateur de son organisme, pas celui d'un autre organisme ;
- un Formateur ne supprime pas le prompt d'un autre utilisateur ;
- le SuperAdmin supprime n'importe quel prompt.
Chaque test vérifie le code HTTP et l'état réel de la base (prompt supprimé ou intact).
"""
from datetime import datetime, timedelta, timezone

import pytest
from app.auth.oauth2 import creer_token_acces
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId


def _entetes(email):
    jeton = creer_token_acces(data={"sub": email}, expires_delta=timedelta(minutes=5))
    return {"Authorization": f"Bearer {jeton}"}


def _inserer_prompt(mongo_access, suivi_documents, proprietaire_email):
    prompt_id = ObjectId()
    mongo_access.prompt_collection.insert_one({
        "_id": prompt_id,
        "user_email": proprietaire_email,
        "user_prompt": "Qu'est-ce que l'apprentissage automatique ?",
        "generated_response": "Réponse de test",
        "modelused": "gpt-4o-mini",
        "page": "test-controle-acces",
        "type": "text",
        "created_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document("prompt", prompt_id)
    return prompt_id


@pytest.fixture
def prompts_deux_organismes(mongo_access, suivi_documents, fabrique_utilisateur_en_base):
    """
    - Organisme de test (A) : un Admin, un Formateur et un Formé, propriétaire de prompt_a
    - Un autre organisme (B) : un Formé, propriétaire de prompt_b
    """
    org_b_id = ObjectId()
    admin_a = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=ID_ORG_TEST)
    formateur_a = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=ID_ORG_TEST)
    forme_a = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=ID_ORG_TEST)
    forme_b = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org_b_id)

    return {
        "admin_a": admin_a["email"],
        "formateur_a": formateur_a["email"],
        "forme_a": forme_a["email"],
        "prompt_a": _inserer_prompt(mongo_access, suivi_documents, forme_a["email"]),
        "prompt_b": _inserer_prompt(mongo_access, suivi_documents, forme_b["email"]),
    }


def _supprimer(client, prompt_id, entetes):
    return client.delete(f"/prompts/delete/{prompt_id}", headers=entetes)


def _existe(mongo_access, prompt_id):
    return mongo_access.prompt_collection.find_one({"_id": prompt_id}) is not None


@pytest.mark.prompts
class TestControleDAccesAuxPrompts:

    def test_le_proprietaire_supprime_son_prompt(self, client, mongo_access, prompts_deux_organismes):
        prompt_id = prompts_deux_organismes["prompt_a"]

        response = _supprimer(client, prompt_id, _entetes(prompts_deux_organismes["forme_a"]))

        assert response.status_code == 200, response.text
        assert not _existe(mongo_access, prompt_id)

    def test_l_admin_supprime_le_prompt_d_un_utilisateur_de_son_organisme(
        self, client, mongo_access, prompts_deux_organismes
    ):
        prompt_id = prompts_deux_organismes["prompt_a"]

        response = _supprimer(client, prompt_id, _entetes(prompts_deux_organismes["admin_a"]))

        assert response.status_code == 200, response.text
        assert not _existe(mongo_access, prompt_id)

    def test_l_admin_ne_supprime_pas_le_prompt_d_un_autre_organisme(
        self, client, mongo_access, prompts_deux_organismes
    ):
        prompt_id = prompts_deux_organismes["prompt_b"]

        response = _supprimer(client, prompt_id, _entetes(prompts_deux_organismes["admin_a"]))

        assert response.status_code == 403, response.text
        assert _existe(mongo_access, prompt_id)

    def test_le_formateur_ne_supprime_pas_le_prompt_d_un_autre_utilisateur(
        self, client, mongo_access, prompts_deux_organismes
    ):
        prompt_id = prompts_deux_organismes["prompt_a"]

        response = _supprimer(client, prompt_id, _entetes(prompts_deux_organismes["formateur_a"]))

        assert response.status_code == 403, response.text
        assert _existe(mongo_access, prompt_id)

    def test_le_superadmin_supprime_n_importe_quel_prompt(
        self, client, mongo_access, tokens_de_connexion, prompts_deux_organismes
    ):
        prompt_id = prompts_deux_organismes["prompt_b"]

        response = _supprimer(client, prompt_id, {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"})

        assert response.status_code == 200, response.text
        assert not _existe(mongo_access, prompt_id)
