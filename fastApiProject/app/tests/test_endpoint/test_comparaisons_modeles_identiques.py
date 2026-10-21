"""POST /prompts/compare : deux modèles identiques sont refusés (400), sans appel au fournisseur."""


def test_compare_refuse_deux_modeles_identiques(client, superadmin_headers):
    reponse = client.post(
        "/prompts/compare",
        params={"model_id_1": "gpt-4o-mini", "model_id_2": "gpt-4o-mini", "page": "test_page"},
        data={"user_prompt": "Bonjour"},
        headers=superadmin_headers,
    )
    assert reponse.status_code == 400, reponse.text
