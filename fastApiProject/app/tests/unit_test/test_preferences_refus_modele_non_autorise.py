"""
Un modèle absent des préférences de l'organisme est refusé (403) avant tout appel au fournisseur.

Le test crée un organisme dédié dont seul mistral-small est autorisé, puis un Formateur de cet organisme
demande gpt-4o-mini.
"""

from datetime import datetime, timezone

import pytest

MOT_DE_PASSE = "TestPassword123!"  # pragma: allowlist secret


@pytest.mark.preferences
def test_un_modele_absent_des_preferences_de_l_organisme_est_refuse(
    client, mongo_access, suivi_documents, fabrique_utilisateur_en_base
):
    organisme = mongo_access.organismes_collection.insert_one({
        "nom": "Organisme préférences",
        "adresse": "1 rue du Test",
        "ville": "Rennes",
        "code_postal": "35000",
        "contact": "contact@prefs.test",
        "org_code": "PREFSREFUS",
        "created_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document("organismes", organisme.inserted_id)
    preference = mongo_access.preference_collection.insert_one({
        "organism_id": organisme.inserted_id,
        "allowed_models": ["mistral-small"],
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document("preference", preference.inserted_id)
    formateur = fabrique_utilisateur_en_base(
        roles=["Formateur"], password=MOT_DE_PASSE, organism_id=organisme.inserted_id
    )
    connexion = client.post("/auth/token", data={"username": formateur["email"], "password": MOT_DE_PASSE})
    assert connexion.status_code == 200, connexion.text

    reponse = client.post(
        "/prompts/create_prompt/gpt-4o-mini",
        params={"page": "test"},
        data={"user_prompt": "Question de test"},
        headers={"Authorization": f"Bearer {connexion.json()['access_token']}"},
    )

    assert reponse.status_code == 403, reponse.text
    assert reponse.json()["detail"] == "Le modèle 'gpt-4o-mini' n'est pas autorisé"
