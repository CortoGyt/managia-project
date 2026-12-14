"""Tests des endpoints de sessions (cycle création-lecture-modification-suppression, validation
de la date) et de /sessions/available-models."""

from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


@pytest.mark.sessions
class TestGestionDesSessions:
    """Tests du cycle de vie des sessions."""

    def test_cycle_creation_lecture_modification_suppression(self, client, tokens_de_connexion, suivi_documents, mongo_access):
        """Créée par le SuperAdmin et assignée au formateur, la session est lue, modifiée puis
        supprimée par ce formateur ; elle est ensuite introuvable."""
        # Le SuperAdmin crée (le Formateur doit passer par le clonage de modèle)
        create_headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        formateur_headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        utilisateur_formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(utilisateur_formateur["_id"])

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # 1. Création
        setup_res = client.post("/sessions/create_session", json={
            "session_name": "Lifecycle Test",
            "formateur_name": "Tester",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=create_headers)
        assert setup_res.status_code == 201, setup_res.text
        session_id = setup_res.json()["_id"]
        suivi_documents.suivre_document("sessions", session_id)
        assert setup_res.json()["session_name"] == "Lifecycle Test"

        # 2. Lecture par le formateur assigné
        get_res = client.get(f"/sessions/get/{session_id}", headers=formateur_headers)
        assert get_res.status_code == 200
        assert get_res.json()["session_name"] == "Lifecycle Test"

        # 3. Modification
        update_res = client.put(f"/sessions/update/{session_id}",
                                json={"description": "Updated Description"},
                                headers=formateur_headers)
        assert update_res.status_code == 200, update_res.text
        assert update_res.json()["description"] == "Updated Description"

        # 4. Suppression, puis session introuvable
        del_res = client.delete(f"/sessions/delete/{session_id}", headers=formateur_headers)
        assert del_res.status_code == 200, del_res.text
        assert client.get(f"/sessions/get/{session_id}", headers=formateur_headers).status_code == 404

    def test_creation_refusee_avec_une_date_invalide(self, client, tokens_de_connexion, mongo_access):
        """Un corps complet dont seul start_time est invalide : 422 sur ce champ."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        utilisateur_formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        end = datetime.now(timezone.utc) + timedelta(hours=2)

        response = client.post("/sessions/create_session", json={
            "session_name": "Bad Date",
            "formateur_name": "Tester",
            "start_time": "yesterday-at-noon",
            "end_time": end.isoformat(),
            "formateur_id": str(utilisateur_formateur["_id"]),
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=headers)

        assert response.status_code == 422
        champs = []
        for erreur in response.json()["errors"]:
            champs.append(erreur["field"])
        assert champs == ["body → start_time"]


@pytest.mark.sessions
class TestEndpointModelesDisponibles:
    """Tests de l'endpoint GET /sessions/available-models."""

    def test_modeles_disponibles_renvoyes_groupes_par_type(self, client, tokens_de_connexion, suivi_documents, mongo_access):
        """Vérifie que /available-models renvoie une réponse correctement groupée pour un utilisateur authentifié avec des droits résolus."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # Récupère l'ID de l'utilisateur
        user_doc = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        user_id = str(user_doc["_id"])
        formateur_id = str(user_doc["_id"])

        # Garantit que l'utilisateur figure dans la liste des membres du groupe
        mongo_access.group_db.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$addToSet": {"membres": user_id}}
        )

        # Création d'une session avec une allocation de modèles précise (un par type)
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Récupère les vrais IDs de modèles depuis la base (la préparation de test exige que ces modèles existent)
        text_model = mongo_access.modeles_config_collection.find_one({"model_id": "gpt-4o-mini"})
        assert text_model is not None, "La fixture de test nécessite que gpt-4o-mini existe dans models_config"

        image_model = mongo_access.modeles_config_collection.find_one({"model_id": "dall-e-3"})
        assert image_model is not None, "La fixture de test nécessite que dall-e-3 existe dans models_config"

        video_model = mongo_access.modeles_config_collection.find_one({"model_id": "amazon-nova-reel-1-0"})
        assert video_model is not None, "La fixture de test nécessite que amazon-nova-reel-1-0 existe dans models_config"

        create_payload = {
            "session_name": "Available Models Test Session",
            "formateur_name": "Test Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": [text_model["model_id"], image_model["model_id"], video_model["model_id"]]
        }

        create_res = client.post("/sessions/create_session", json=create_payload, headers=headers)
        assert create_res.status_code in [200, 201]
        session_id = create_res.json().get("id") or create_res.json().get("_id")
        suivi_documents.suivre_document("sessions", session_id)

        # Interroge les modèles disponibles à un instant compris dans la session (avec le jeton du current_user)
        formateur_headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
        query_timestamp = (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/available-models?timestamp={query_timestamp}",
            headers=formateur_headers
        )

        assert response.status_code == 200
        data = response.json()

        # Vérifie le groupement précis : les trois types sont présents, chacun avec exactement un modèle
        assert isinstance(data, dict)
        assert "text" in data, "Le type 'text' est attendu dans la réponse"
        assert "image" in data, "Le type 'image' est attendu dans la réponse"
        assert "video" in data, "Le type 'video' est attendu dans la réponse"

        # Vérifie que chaque type contient exactement un modèle
        assert len(data["text"]) == 1, f"1 modèle text attendu, {len(data['text'])} obtenu"
        assert len(data["image"]) == 1, f"1 modèle image attendu, {len(data['image'])} obtenu"
        assert len(data["video"]) == 1, f"1 modèle video attendu, {len(data['video'])} obtenu"

        # Vérifie que les bons modèles figurent dans chaque type
        assert data["text"][0]["model_id"] == "gpt-4o-mini", f"gpt-4o-mini attendu dans text, obtenu {data['text'][0]['model_id']}"
        assert data["image"][0]["model_id"] == "dall-e-3", f"dall-e-3 attendu dans image, obtenu {data['image'][0]['model_id']}"
        assert data["video"][0]["model_id"] == "amazon-nova-reel-1-0", f"amazon-nova-reel-1-0 attendu dans video, obtenu {data['video'][0]['model_id']}"

        # Vérifie que display_name existe pour chacun
        assert "display_name" in data["text"][0]
        assert "display_name" in data["image"][0]
        assert "display_name" in data["video"][0]

    def test_modeles_disponibles_dictionnaire_vide_sans_droits(self, client, tokens_de_connexion):
        """Vérifie que /available-models renvoie 200 avec un dictionnaire vide quand l'utilisateur n'a aucun droit résolu."""
        formateur_headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        # Interroge à un instant où aucune session ne chevauche (futur lointain)
        future_timestamp = (datetime.now(timezone.utc) + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/available-models?timestamp={future_timestamp}",
            headers=formateur_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert data == {}
