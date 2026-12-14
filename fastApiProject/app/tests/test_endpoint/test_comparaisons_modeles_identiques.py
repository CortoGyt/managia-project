"""POST /prompts/compare : deux modèles identiques sont refusés (400), avec le message affiché par le front."""


def test_compare_refuse_deux_modeles_identiques(client, entetes_superadmin):
    reponse = client.post(
        "/prompts/compare",
        params={"model_id_1": "gpt-4o-mini", "model_id_2": "gpt-4o-mini", "page": "test_page"},
        data={"user_prompt": "Bonjour"},
        headers=entetes_superadmin,
    )
    assert reponse.status_code == 400, reponse.text
    assert reponse.json()["detail"] == "Choisissez deux modèles différents pour comparer"
