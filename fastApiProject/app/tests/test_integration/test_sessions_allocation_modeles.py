"""
Test pour vérifier que model_allocation est correctement stocké et récupéré dans les sessions.
Teste le flux complet : création d'une session avec des modèles -> récupération de la session -> vérification des modèles stockés.
"""

from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST
from bson import ObjectId


def _convertir_en_objectid(doc_id):
    """Fonction utilitaire pour convertir un ID chaîne en ObjectId pour le suivi des documents."""
    if isinstance(doc_id, str):
        try:
            return ObjectId(doc_id)
        except Exception:  # noqa: BLE001
            return doc_id
    return doc_id


@pytest.mark.sessions
class TestAllocationDeModelesDesSessions:
    """Teste le champ model_allocation lors de la création et de la récupération d'une session."""

    def test_creation_avec_allocation_de_modeles_puis_lecture(
        self, client, tokens_de_connexion, suivi_documents, mongo_access
    ):
        """
        Test : création d'une session avec model_allocation, puis récupération.
        Attendu : session_allocation devrait contenir les IDs des modèles sélectionnés.
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # Récupère l'ID du formateur depuis la base de données
        utilisateur_formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(utilisateur_formateur["_id"]) if utilisateur_formateur else "test-formateur-id"

        # Récupère les modèles disponibles (véritables modèles de la base de données)
        available_models = list(mongo_access.modeles_config_collection.find({}).limit(2))

        assert available_models, "Aucun modèle disponible en base pour ce test"

        # Extraction de 1 à 2 IDs de modèle
        selected_model_ids = []
        for model in available_models[:2]:
            selected_model_ids.append(model["model_id"])
        print(f"\n[OK] {len(selected_model_ids)} modèles sélectionnés : {selected_model_ids}")

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # CRÉATION : session avec model_allocation
        payload = {
            "session_name": f"Test Session with Models {datetime.now().isoformat()}",
            "description": "Testing model_allocation persistence",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": selected_model_ids,  # ← Le point clé : inclure les modèles
        }

        print("\n[OK] Création de la session avec le payload :")
        print(f"  - model_allocation : {payload['model_allocation']}")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)

        print(f"\n[OK] Statut de la réponse de création : {create_response.status_code}")
        assert create_response.status_code in [200, 201], f"Échec de la création de la session : {create_response.text}"

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")

        print(f"[OK] ID de session créé : {session_id}")
        print(f"[OK] model_allocation dans la réponse de création : {created_session.get('model_allocation')}")

        # Suivi pour le nettoyage : conversion de l'ID chaîne en ObjectId
        suivi_documents.suivre_document("sessions", _convertir_en_objectid(session_id))

        # RÉCUPÉRATION : récupère la session
        fetch_response = client.get(f"/sessions/get/{session_id}", headers=headers)
        print(f"\n[OK] Statut de la réponse de récupération : {fetch_response.status_code}")
        assert fetch_response.status_code == 200, f"Échec de la récupération de la session : {fetch_response.text}"

        fetched_session = fetch_response.json()
        stored_models = fetched_session.get("model_allocation", [])

        print(f"\n[OK] model_allocation dans la session récupérée : {stored_models}")
        print(f"  Type : {type(stored_models)}")
        print(f"  Longueur : {len(stored_models) if isinstance(stored_models, list) else 'N/A'}")

        # VÉRIFICATION : model_allocation correspond à ce qui a été envoyé
        assert isinstance(stored_models, list), f"model_allocation devrait être une liste, obtenu {type(stored_models)}"
        assert len(stored_models) == len(selected_model_ids), \
            f"{len(selected_model_ids)} modèles attendus, {len(stored_models)} obtenus"
        assert set(stored_models) == set(selected_model_ids), \
            f"Les IDs de modèle ne correspondent pas. Attendu {selected_model_ids}, obtenu {stored_models}"

        print(f"\n[OK] SUCCÈS : session créée avec model_allocation {selected_model_ids}")
        print(f"[SUCCÈS] SUCCÈS : la session récupérée a model_allocation {stored_models}")
        print("[SUCCÈS] SUCCÈS : les valeurs correspondent exactement")

    def test_creation_sans_allocation_donne_une_liste_vide(
        self, client, tokens_de_connexion, suivi_documents, mongo_access
    ):
        """
        Test : création d'une session SANS le champ model_allocation.
        Attendu : model_allocation devrait valoir par défaut [] (liste vide).
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # Récupère l'ID du formateur depuis la base de données
        utilisateur_formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(utilisateur_formateur["_id"]) if utilisateur_formateur else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # CRÉATION : session SANS le champ model_allocation
        payload = {
            "session_name": f"Test Session No Models {datetime.now().isoformat()}",
            "description": "Testing model_allocation default (empty list)",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            # NOTE : model_allocation volontairement omis
        }

        print("\n[OK] Création de la session SANS le champ model_allocation")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)
        assert create_response.status_code in [200, 201]

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")
        print(f"[OK] ID de session créé : {session_id}")
        print(f"[OK] model_allocation dans la réponse de création : {created_session.get('model_allocation')}")

        # Suivi pour le nettoyage : conversion de l'ID chaîne en ObjectId
        suivi_documents.suivre_document("sessions", _convertir_en_objectid(session_id))

        # RÉCUPÉRATION : récupère la session
        fetch_response = client.get(f"/sessions/get/{session_id}", headers=headers)
        assert fetch_response.status_code == 200

        fetched_session = fetch_response.json()
        stored_models = fetched_session.get("model_allocation", [])

        print(f"[OK] model_allocation dans la session récupérée : {stored_models}")

        # VÉRIFICATION : model_allocation vaut par défaut une liste vide
        assert isinstance(stored_models, list), f"model_allocation devrait être une liste, obtenu {type(stored_models)}"
        assert stored_models == [], f"Liste vide attendue, obtenu {stored_models}"

        print("\n[SUCCÈS] SUCCÈS : une session sans model_allocation vaut par défaut []")
