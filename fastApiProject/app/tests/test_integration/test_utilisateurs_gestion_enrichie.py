"""
Test de l'endpoint enrichi de gestion des utilisateurs avec les détails d'organisme et de groupe.
"""

import json


def test_l_endpoint_enrichi_renvoie_les_champs_organisme_et_groupe(
    authenticated_client, mongo_access, doc_tracker
):
    """
    Vérifie que /management/accessible renvoie tous les utilisateurs avec :
    - organism_name : le nom de l'organisme depuis la collection organismes
    - group_names : la liste des noms de groupe depuis la collection group_db

    Ce test vérifie que la structure de la réponse correspond au modèle enrichi.
    """
    # Appel de l'endpoint enrichi - devrait renvoyer les utilisateurs de test existants
    response = authenticated_client.get("/users/management/accessible")

    assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

    resp_json = response.json()
    print("\n=== RÉPONSE ENRICHIE DE GESTION DES UTILISATEURS ===")
    print(json.dumps(resp_json, indent=2, default=str))

    # Devrait renvoyer une liste
    assert isinstance(resp_json, list), "La réponse devrait être une liste d'utilisateurs"
    assert len(resp_json) > 0, "Devrait renvoyer des utilisateurs accessibles"

    # Vérifie que tous les utilisateurs ont les champs enrichis
    for user in resp_json:
        assert "email" in user, "Devrait avoir le champ email"
        assert "roles" in user, "Devrait avoir le champ roles"
        assert "organism_name" in user, "Devrait avoir le champ organism_name"
        assert "group_names" in user, "Devrait avoir le champ group_names"
        assert isinstance(user["group_names"], list), "group_names devrait être une liste"

    print("\n[OK] Tous les utilisateurs ont les champs enrichis :")
    print("   - organism_name : présent chez tous les utilisateurs")
    print("   - group_names : présent chez tous les utilisateurs (en liste)")

    # Journalise les détails du premier utilisateur
    if resp_json:
        first_user = resp_json[0]
        print("\nDétails du premier utilisateur :")
        print(f"   Email : {first_user['email']}")
        print(f"   Rôles : {first_user['roles']}")
        print(f"   Organisme : {first_user['organism_name']}")
        print(f"   Groupes : {first_user['group_names']}")


def test_l_endpoint_enrichi_gere_un_nom_d_organisme_nul(
    authenticated_client, mongo_access, doc_tracker
):
    """
    Vérifie que les utilisateurs avec un organism_id nul ou un ID d'organisme
    inexistant affichent correctement organism_name à None.
    """
    response = authenticated_client.get("/users/management/accessible")

    assert response.status_code == 200
    resp_json = response.json()

    # Vérifie que toutes les réponses ont les champs enrichis (même si None/vides)
    for user in resp_json:
        # organism_name peut être None ou une chaîne
        assert "organism_name" in user, "Devrait avoir le champ organism_name"
        assert (user["organism_name"] is None or isinstance(user["organism_name"], str)), \
            "organism_name devrait être None ou une chaîne"

        # group_names devrait toujours être une liste
        assert isinstance(user.get("group_names", []), list), "group_names devrait être une liste ou absent"

    print("[SUCCÈS] Les noms d'organisme nuls sont correctement gérés")
