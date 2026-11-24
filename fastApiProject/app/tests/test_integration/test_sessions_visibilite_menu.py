"""
Tests QA : visibilité du menu de session via le résolveur de droits sur les modèles

Teste que l'endpoint GET /sessions/available-models filtre et groupe correctement
les modèles selon les états d'allocation de session (zéro/partiel/complet/expiré)
pour les rôles Admin et Formateur.

Ne teste PAS le rendu front : uniquement la sortie du résolveur de modèles côté backend.
Vérifie que les sessions expirées sont totalement exclues de la sortie du résolveur.

Isolation par fenêtre temporelle :
- Chaque état (zéro/partiel/complet/expiré) a une fenêtre temporelle non chevauchante
- Les tests interrogent l'horodatage approprié pour chaque état
- L'état expiré interroge l'heure actuelle (après la fin de la session), confirmant l'exclusion
"""


import pytest


@pytest.mark.sessions
class TestVisibiliteDuMenuSelonLEtatDAllocation:
    """Teste GET /sessions/available-models sur les combinaisons rôle × état."""

    @pytest.mark.parametrize("role_key,expected_visible_by_state", [
        (
            "admin",
            {
                "zero": {},  # Aucun modèle
                "partial": ["text"],  # Seule la clé text est présente
                "full": ["text", "image", "video"],  # Les trois clés sont présentes
                "expired": {},  # Session expirée totalement exclue
            }
        ),
        (
            "formateur",
            {
                "zero": {},
                "partial": ["text"],
                "full": ["text", "image", "video"],
                "expired": {},
            }
        ),
    ])
    def test_modeles_disponibles_selon_l_etat_d_allocation(
        self,
        client,
        tokens_de_connexion,
        donnees_visibilite_qa_session,
        role_key: str,
        expected_visible_by_state: dict[str, list[str]],
    ):
        """
        Vérifie que GET /sessions/available-models renvoie les bons types de modèles pour chaque état d'allocation.

        Pour chaque état (zéro/partiel/complet/expiré) :
        - Interroge avec l'horodatage propre à l'état (fenêtres non chevauchantes)
        - Vérifie que la réponse contient exactement les clés de type de modèle attendues
        - Vérifie que les objets modèle contiennent model_id et display_name
        - Pour l'état expiré : vérification explicite que la session est exclue par le contrôle temporel
        """
        # Récupère le jeton et les modèles pour ce rôle
        token = tokens_de_connexion[role_key]
        headers = {"Authorization": f"Bearer {token}"}
        query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

        # Teste chaque état d'allocation
        for state_name, expected_types in expected_visible_by_state.items():
            # Utilise l'horodatage propre à l'état de la fixture (fenêtres non chevauchantes)
            timestamp = query_timestamps[state_name]

            # Appel de l'endpoint
            response = client.get(
                "/sessions/available-models",
                params={"timestamp": timestamp},
                headers=headers
            )

            # Vérifie que la réponse est 200
            assert response.status_code == 200, \
                f"Attendu 200, obtenu {response.status_code} pour {role_key}/{state_name}. Réponse : {response.json()}"

            data = response.json()

            # Vérifie que la réponse est un dictionnaire
            assert isinstance(data, dict), \
                f"Réponse en dictionnaire attendue, obtenu {type(data).__name__} pour {role_key}/{state_name}"

            # Vérifie que les clés de type attendues sont exactement présentes
            actual_types = sorted(data.keys())
            expected_sorted = sorted(expected_types)
            assert actual_types == expected_sorted, \
                f"Types attendus {expected_sorted}, obtenu {actual_types} pour {role_key}/{state_name}. Réponse : {data}"

            # Pour chaque type attendu, vérifie la structure et le décompte
            for type_key in expected_types:
                models_list = data[type_key]
                assert isinstance(models_list, list), \
                    f"{type_key} devrait être une liste, obtenu {type(models_list).__name__} pour {role_key}/{state_name}"

                # Chaque modèle de la liste devrait avoir model_id et display_name
                for model_obj in models_list:
                    assert isinstance(model_obj, dict), \
                        f"L'objet modèle devrait être un dictionnaire, obtenu {type(model_obj).__name__} dans {type_key} pour {role_key}/{state_name}"
                    assert "model_id" in model_obj, \
                        f"'model_id' manquant dans le modèle {type_key} pour {role_key}/{state_name}"
                    assert "display_name" in model_obj, \
                        f"'display_name' manquant dans le modèle {type_key} pour {role_key}/{state_name}"

            # Validation de la session expirée : vérification explicite
            if state_name == "expired":
                assert len(data) == 0, \
                    f"Session expirée correctement exclue (basé sur le temps, PAS sur une révocation) : dictionnaire vide attendu, obtenu {data} pour {role_key}"


@pytest.mark.sessions
def test_zero_modele_renvoie_un_dictionnaire_vide(client, tokens_de_connexion, donnees_visibilite_qa_session):
    """Vérifie que l'état d'allocation zéro renvoie un dictionnaire totalement vide au bon horodatage."""
    token = tokens_de_connexion["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['zero']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()
    assert data == {}, f"Dictionnaire vide attendu pour une allocation zéro, obtenu {data}"


@pytest.mark.sessions
def test_allocation_partielle_texte_uniquement(client, tokens_de_connexion, donnees_visibilite_qa_session):
    """Vérifie que l'allocation partielle (text uniquement) ne renvoie que le type text au bon horodatage."""
    token = tokens_de_connexion["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['partial']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # L'état partiel doit avoir exactement la clé 'text', aucune autre
    assert "text" in data, "L'état partiel doit inclure les modèles text"
    assert "image" not in data, "L'état partiel ne doit PAS inclure les modèles image"
    assert "video" not in data, "L'état partiel ne doit PAS inclure les modèles video"
    assert len(data.keys()) == 1, f"L'état partiel devrait avoir exactement 1 clé de type, obtenu {list(data.keys())}"


@pytest.mark.sessions
def test_allocation_complete_tous_les_types(client, tokens_de_connexion, donnees_visibilite_qa_session):
    """Vérifie que l'allocation complète renvoie les types text + image + video au bon horodatage."""
    token = tokens_de_connexion["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['full']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # L'allocation complète doit avoir les trois clés de type
    assert "text" in data, "L'allocation complète doit inclure les modèles text"
    assert "image" in data, "L'allocation complète doit inclure les modèles image"
    assert "video" in data, "L'allocation complète doit inclure les modèles video"
    assert len(data.keys()) == 3, f"L'allocation complète devrait avoir exactement 3 clés de type, obtenu {list(data.keys())}"


@pytest.mark.sessions
def test_session_expiree_exclue(client, tokens_de_connexion, donnees_visibilite_qa_session):
    """
    EXPLICITE : une session expirée est totalement exclue de la sortie du résolveur.

    Il ne s'agit PAS d'une révocation. Les sessions dont end_time <= query_timestamp
    sont exclues par un contrôle d'intervalle basé sur le temps (start <= ts < end).
    L'horodatage de la requête est APRÈS la fin de la session, confirmant l'exclusion basée sur le temps.
    """
    token = tokens_de_connexion["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    # Interroge à l'horodatage de l'état "expired" (après end_time de la session)
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['expired']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Seule une session expirée existe à cet horodatage, et le contrôle basé sur le temps l'exclut
    assert data == {}, \
        f"Session expirée correctement exclue (contrôle d'intervalle basé sur le temps) : dictionnaire vide attendu, obtenu {data}"


@pytest.mark.sessions
def test_zero_modele_en_isolation(
    client, tokens_de_connexion, donnees_visibilite_qa_session
):
    """Test autonome : l'état d'allocation zéro renvoie un dictionnaire vide lorsqu'isolé à son horodatage."""
    token = tokens_de_connexion["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    # Interroge à l'horodatage isolé de l'état zéro
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['zero']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()
    assert data == {}, \
        f"L'état zéro doit renvoyer un dictionnaire vide lorsqu'interrogé à son horodatage isolé, obtenu {data}"


@pytest.mark.sessions
def test_allocation_partielle_texte_uniquement_en_isolation(
    client, tokens_de_connexion, donnees_visibilite_qa_session
):
    """Test autonome : l'allocation partielle (text uniquement) exclut image/video lorsqu'isolée."""
    token = tokens_de_connexion["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    # Interroge à l'horodatage isolé de l'état partiel
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['partial']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # L'état partiel doit avoir uniquement text
    assert "text" in data, "L'état partiel doit inclure text"
    assert "image" not in data, "L'état partiel ne doit PAS inclure image"
    assert "video" not in data, "L'état partiel ne doit PAS inclure video"


@pytest.mark.sessions
def test_allocation_complete_en_isolation(
    client, tokens_de_connexion, donnees_visibilite_qa_session
):
    """Test autonome : l'allocation complète inclut les trois types lorsqu'isolée."""
    token = tokens_de_connexion["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    # Interroge à l'horodatage isolé de l'état complet
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['full']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # L'état complet doit avoir les trois types
    assert "text" in data, "L'état complet doit inclure text"
    assert "image" in data, "L'état complet doit inclure image"
    assert "video" in data, "L'état complet doit inclure video"
    assert sorted(data.keys()) == ["image", "text", "video"], \
        f"L'état complet doit avoir exactement text/image/video, obtenu {sorted(data.keys())}"


@pytest.mark.sessions
def test_exclusion_d_une_session_expiree_selon_l_heure_et_non_le_statut(
    client, tokens_de_connexion, donnees_visibilite_qa_session
):
    """
    CRITIQUE : l'exclusion d'une session expirée est purement basée sur le temps
    (end_time <= timestamp), PAS sur le champ status de la session.

    Ce test documente explicitement que les sessions en dehors de l'intervalle
    temporel [start_time, end_time) sont exclues, quel que soit leur champ status.
    """
    token = tokens_de_connexion["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = donnees_visibilite_qa_session["query_timestamps"]

    # Interroge à l'horodatage de l'état expiré (après end_time de la session)
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['expired']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Une session expirée devrait être totalement exclue par le contrôle temporel
    assert data == {}, \
        f"Dictionnaire vide attendu (exclusion basée sur le temps d'une session expirée), obtenu {data}"
