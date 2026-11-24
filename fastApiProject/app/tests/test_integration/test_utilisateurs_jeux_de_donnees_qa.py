"""
Fixture QA : données de test de désambiguïsation du matricule

Crée 2 utilisateurs de test ou plus avec un nom+prénom identiques mais des
matricules différents. Teste la visibilité dans :
  - le menu déroulant Formateur (AdminSessionsManagement, Inscription-Form)
  - la recherche/le listing des utilisateurs (users-management.tsx)

Utilisation :
  @pytest.mark.matricule
  def test_duplicate_name_matricule_search(client, utilisateurs_homonymes_matricule):
      user1, user2 = utilisateurs_homonymes_matricule
      # Les deux s'affichent comme "Jean Dupont" mais avec des matricules différents dans le menu déroulant/la recherche
"""


import pytest

# TEST DE FUMÉE

@pytest.mark.matricule
def test_fixture_de_desambiguisation_des_matricules_renvoie_la_structure_attendue(utilisateurs_homonymes_matricule):
    """
    Test de fumée : vérifie que la fixture utilisateurs_homonymes_matricule renvoie la structure attendue.

    Valide :
    - Renvoie un tuple de longueur 2
    - Les deux sont des dictionnaires (documents MongoDB) avec _id, email, nom, prenom, matricule
    - nom et prenom sont identiques entre les deux
    - Les matricules sont différents
    """
    # Validation de la structure du tuple
    assert isinstance(utilisateurs_homonymes_matricule, tuple), "La fixture devrait renvoyer un tuple"
    assert len(utilisateurs_homonymes_matricule) == 2, f"2 utilisateurs attendus, {len(utilisateurs_homonymes_matricule)} obtenus"

    user1, user2 = utilisateurs_homonymes_matricule

    # Validation de la structure de user1
    assert isinstance(user1, dict), "user1 devrait être un dictionnaire"
    assert "_id" in user1, "_id manquant dans user1"
    assert "email" in user1, "email manquant dans user1"
    assert "nom" in user1, "nom manquant dans user1"
    assert "prenom" in user1, "prenom manquant dans user1"
    assert "matricule" in user1, "matricule manquant dans user1"

    # Validation de la structure de user2
    assert isinstance(user2, dict), "user2 devrait être un dictionnaire"
    assert "_id" in user2, "_id manquant dans user2"
    assert "email" in user2, "email manquant dans user2"
    assert "nom" in user2, "nom manquant dans user2"
    assert "prenom" in user2, "prenom manquant dans user2"
    assert "matricule" in user2, "matricule manquant dans user2"

    # Validation de l'identité de nom+prenom
    assert user1["nom"] == user2["nom"], f"Les noms devraient correspondre : {user1['nom']} vs {user2['nom']}"
    assert user1["nom"] == "Dupont", f"nom='Dupont' attendu, obtenu '{user1['nom']}'"
    assert user1["prenom"] == user2["prenom"], f"Les prénoms devraient correspondre : {user1['prenom']} vs {user2['prenom']}"
    assert user1["prenom"] == "Jean", f"prenom='Jean' attendu, obtenu '{user1['prenom']}'"

    # Validation de la différence de matricules
    assert user1["matricule"] != user2["matricule"], "Les matricules devraient être différents"
    assert user1["matricule"] == "TEST-FO-DUP-001", f"Matricule de user1 incohérent : {user1['matricule']}"
    assert user2["matricule"] == "TEST-FO-DUP-002", f"Matricule de user2 incohérent : {user2['matricule']}"

    # Validation de la différence d'emails (créés avec des emails différents)
    assert user1["email"] != user2["email"], "Les emails devraient être différents"

    print("\n[OK] TEST DE FUMÉE RÉUSSI : structure de la fixture utilisateurs_homonymes_matricule valide")
