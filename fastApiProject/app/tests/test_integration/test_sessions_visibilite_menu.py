"""
Visibilité du menu de session via le résolveur de droits sur les modèles (GET /sessions/available-models).

Pour l'Admin et le Formateur, les types de modèles renvoyés suivent l'état d'allocation de la session :
aucun modèle, allocation partielle, complète, et session expirée (totalement exclue). Chaque état a sa propre
fenêtre horaire dans la fixture donnees_visibilite_qa_session, et le test interroge à l'horaire de chaque état.
Le rendu du front n'est pas testé ici.
"""

import pytest

TYPES_ATTENDUS_PAR_ETAT = {
    "zero": [],
    "partial": ["text"],
    "full": ["image", "text", "video"],
    "expired": [],
}


@pytest.mark.sessions
class TestVisibiliteDuMenuSelonLEtatDAllocation:

    @pytest.mark.parametrize("role_key", ["admin", "formateur"])
    def test_modeles_disponibles_selon_l_etat_d_allocation(
        self, client, tokens_de_connexion, donnees_visibilite_qa_session, role_key
    ):
        headers = {"Authorization": f"Bearer {tokens_de_connexion[role_key]}"}
        horaires = donnees_visibilite_qa_session["query_timestamps"]

        for state_name, types_attendus in TYPES_ATTENDUS_PAR_ETAT.items():
            response = client.get(
                "/sessions/available-models", params={"timestamp": horaires[state_name]}, headers=headers
            )

            assert response.status_code == 200, f"{role_key}/{state_name} : {response.text}"
            data = response.json()
            assert sorted(data.keys()) == types_attendus, f"{role_key}/{state_name} : {data}"
            for type_key in types_attendus:
                for modele in data[type_key]:
                    assert "model_id" in modele, f"{role_key}/{state_name} : {modele}"
                    assert "display_name" in modele, f"{role_key}/{state_name} : {modele}"
