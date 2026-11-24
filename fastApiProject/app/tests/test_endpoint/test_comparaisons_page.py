"""GET /prompts/lister_comparaisons_page : isolation entre utilisateurs."""

from datetime import datetime, timezone

import pytest

PAGE = "pytest_isolation_page"


def _comparaison(email, comparison_id):
    return {
        "type": "comparison",
        "comparison_id": comparison_id,
        "user_email": email,
        "user_prompt": "isolation",
        "responses": [],
        "page": PAGE,
        "created_at": datetime.now(timezone.utc),
    }


@pytest.mark.prompts
def test_la_liste_par_page_ne_contient_que_mes_comparaisons(
    client,
    mongo_access,
    suivi_documents,
    preparer_utilisateurs_de_test,
    formateur_headers,
    entetes_forme,
):
    email_formateur = preparer_utilisateurs_de_test["formateur"]["email"]
    email_eleve = preparer_utilisateurs_de_test["formé"]["email"]
    collection = mongo_access.prompt_collection
    for email, cid in ((email_formateur, "iso-formateur"), (email_eleve, "iso-eleve")):
        suivi_documents.suivre_document(
            "prompt", collection.insert_one(_comparaison(email, cid)).inserted_id
        )

    reponse = client.get(
        f"/prompts/list_comparisons_page?page={PAGE}", headers=entetes_forme
    )
    assert reponse.status_code == 200
    assert [c["comparison_id"] for c in reponse.json()] == ["iso-eleve"]

    reponse = client.get(
        f"/prompts/list_comparisons_page?page={PAGE}", headers=formateur_headers
    )
    assert reponse.status_code == 200
    assert [c["comparison_id"] for c in reponse.json()] == ["iso-formateur"]
