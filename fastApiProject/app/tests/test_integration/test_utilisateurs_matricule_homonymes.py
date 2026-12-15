"""
Deux formateurs homonymes (« Jean Dupont ») aux matricules différents ne sont ni confondus ni fusionnés
par GET /users/management/formaturs et GET /users/management/accessible.
"""


def _entree(utilisateurs, email):
    trouve = None
    for utilisateur in utilisateurs:
        if utilisateur["email"] == email:
            trouve = utilisateur
    assert trouve is not None, f"{email} absent de la réponse"
    return trouve


def test_formateurs_chaque_matricule_est_attribue_au_bon_utilisateur(
    client, tokens_de_connexion, utilisateurs_homonymes_matricule
):
    user1_doc, user2_doc = utilisateurs_homonymes_matricule
    headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

    response = client.get("/users/management/formaturs", headers=headers)

    assert response.status_code == 200, response.text
    assert _entree(response.json(), user1_doc["email"])["matricule"] == user1_doc["matricule"]
    assert _entree(response.json(), user2_doc["email"])["matricule"] == user2_doc["matricule"]


def test_accessibles_chaque_homonyme_garde_son_identifiant_et_son_matricule(
    client, tokens_de_connexion, utilisateurs_homonymes_matricule
):
    user1_doc, user2_doc = utilisateurs_homonymes_matricule
    headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

    response = client.get("/users/management/accessible", headers=headers)

    assert response.status_code == 200, response.text
    for document in (user1_doc, user2_doc):
        entree = _entree(response.json(), document["email"])
        assert entree["id"] == str(document["_id"])
        assert entree["matricule"] == document["matricule"]
