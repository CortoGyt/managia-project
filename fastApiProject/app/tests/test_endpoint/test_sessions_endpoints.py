from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


@pytest.mark.sessions
class TestSessionManagement:
    """Tests du cycle de vie des sessions : planification, listing et modification."""

    def test_create_session_success(self, client, login_tokens, doc_tracker, mongo_access):
        """Vérifie qu'une session peut être créée par le SuperAdmin."""
        # Utilise le SuperAdmin pour créer la session (le Formateur doit utiliser l'endpoint de clonage de modèle)
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        # Récupère l'ID du formateur depuis la base de données
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "AI Workshop 2026",
            "description": "Learning FastAPI and LLMs",
            "formateur_name": "John Doe",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        assert response.status_code in [200, 201]
        data = response.json()
        session_id = data.get("id") or data.get("_id")

        assert session_id is not None
        doc_tracker.track("sessions", session_id)
        assert data["session_name"] == "AI Workshop 2026"

    def test_get_session_lifecycle(self, client, login_tokens, doc_tracker, mongo_access):
        """Test d'intégration pour la lecture, la mise à jour et la suppression d'une session précise."""
        # Utilise le SuperAdmin pour créer (le Formateur doit utiliser l'endpoint de clonage de modèle)
        create_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        # Utilise le Formateur pour lire/mettre à jour/supprimer sa session assignée
        formateur_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        # Récupère l'ID du formateur depuis la base de données
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # 1. PRÉPARATION : création de la session (en tant que SuperAdmin, assignée au formateur)
        setup_res = client.post("/sessions/create_session", json={
            "session_name": "Lifecycle Test",
            "formateur_name": "Tester",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=create_headers)

        assert setup_res.status_code in [200, 201]
        session_id = setup_res.json().get("id") or setup_res.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # 2. LECTURE (le Formateur peut lire sa session assignée)
        get_res = client.get(f"/sessions/get/{session_id}", headers=formateur_headers)
        assert get_res.status_code == 200
        assert get_res.json()["session_name"] == "Lifecycle Test"

        # 3. MISE À JOUR (le Formateur peut mettre à jour sa session assignée)
        update_res = client.put(f"/sessions/update/{session_id}",
                                json={"description": "Updated Description"},
                                headers=formateur_headers)
        assert update_res.status_code in [200, 204]

        # 4. SUPPRESSION (le Formateur peut supprimer sa session assignée)
        del_res = client.delete(f"/sessions/delete/{session_id}", headers=formateur_headers)
        assert del_res.status_code in [200, 204]

    def test_create_session_invalid_input(self, client, login_tokens):
        """Vérifie les erreurs de validation pour des dates invalides ou une authentification manquante."""
        # Pas d'authentification
        res_no_auth = client.post("/sessions/create_session", data={"session_name": "Ghost"})
        assert res_no_auth.status_code in [401, 403]

        # Date invalide
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        res_bad_date = client.post("/sessions/create_session", data={
            "session_name": "Bad Date",
            "start_time": "yesterday-at-noon"
        }, headers=headers)
        assert res_bad_date.status_code in [400, 422]

    def test_get_all_sessions(self, client, login_tokens):
        """Vérifie que l'endpoint de liste fonctionne et renvoie une collection."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.get("/sessions/all_session/", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)


@pytest.mark.sessions
class TestModelRightsEndpoint:
    """Tests de l'endpoint GET /sessions/model-rights."""

    def test_get_model_rights_valid_user(self, client, login_tokens, doc_tracker, mongo_access):
        """Vérifie que les droits sur les modèles sont correctement résolus pour un utilisateur avec des sessions qui se chevauchent."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Récupère l'ID de l'utilisateur
        user_doc = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        user_id = str(user_doc["_id"])
        formateur_id = str(user_doc["_id"])

        # Garantit que l'utilisateur figure dans la liste des membres du groupe
        mongo_access.group_db.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$addToSet": {"membres": user_id}}
        )

        # Création d'une session avec une allocation de modèles précise
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_payload = {
            "session_name": "Model Rights Test Session",
            "formateur_name": "Test Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": ["gpt-4o-mini", "mistral-small"]
        }

        create_res = client.post("/sessions/create_session", json=create_payload, headers=headers)
        assert create_res.status_code in [200, 201]
        session_id = create_res.json().get("id") or create_res.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Interroge les droits sur les modèles au moment où la session chevauche (sans fuseau horaire pour l'encodage URL)
        query_timestamp = (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/model-rights?user_id={user_id}&timestamp={query_timestamp}",
            headers=headers
        )

        assert response.status_code == 200
        data = response.json()
        assert "model_ids" in data
        assert isinstance(data["model_ids"], list)
        # Doit inclure les modèles de la session où l'utilisateur fait partie du groupe
        assert set(data["model_ids"]) >= {"gpt-4o-mini", "mistral-small"}

    def test_get_model_rights_nonexistent_user(self, client, login_tokens):
        """Vérifie que l'endpoint des droits sur les modèles gère correctement un utilisateur inexistant."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Utilise un faux ObjectId inexistant
        fake_user_id = str(ObjectId())

        response = client.get(
            f"/sessions/model-rights?user_id={fake_user_id}",
            headers=headers
        )

        # Doit renvoyer 200 avec une liste vide (aucune session trouvée pour cet utilisateur)
        assert response.status_code == 200
        data = response.json()
        assert "model_ids" in data
        assert data["model_ids"] == []

    def test_get_model_rights_no_auth(self, client):
        """Vérifie que /model-rights renvoie 401 sans jeton d'authentification."""
        user_id = str(ObjectId())

        response = client.get(f"/sessions/model-rights?user_id={user_id}")

        assert response.status_code == 401

    def test_available_models_grouped_response(self, client, login_tokens, doc_tracker, mongo_access):
        """Vérifie que /available-models renvoie une réponse correctement groupée pour un utilisateur authentifié avec des droits résolus."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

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
        text_model = mongo_access.models_config_collection.find_one({"model_id": "gpt-4o-mini"})
        assert text_model is not None, "La fixture de test nécessite que gpt-4o-mini existe dans models_config"

        image_model = mongo_access.models_config_collection.find_one({"model_id": "dall-e-3"})
        assert image_model is not None, "La fixture de test nécessite que dall-e-3 existe dans models_config"

        video_model = mongo_access.models_config_collection.find_one({"model_id": "amazon-nova-reel-1-0"})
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
        doc_tracker.track("sessions", session_id)

        # Interroge les modèles disponibles à un instant compris dans la session (avec le jeton du current_user)
        formateur_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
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

    def test_available_models_empty_rights(self, client, login_tokens):
        """Vérifie que /available-models renvoie 200 avec un dictionnaire vide quand l'utilisateur n'a aucun droit résolu."""
        formateur_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        # Interroge à un instant où aucune session ne chevauche (futur lointain)
        future_timestamp = (datetime.now(timezone.utc) + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/available-models?timestamp={future_timestamp}",
            headers=formateur_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert data == {}

    def test_available_models_no_auth(self, client):
        """Vérifie que /available-models renvoie 401 sans jeton d'authentification."""
        response = client.get("/sessions/available-models")

        assert response.status_code == 401

    def test_available_models_ignores_foreign_user_id(self, client, login_tokens, doc_tracker, mongo_access):
        """Vérifie que /available-models ne peut pas être manipulé via le paramètre user_id pour accéder à des sessions non autorisées.

        Prouve que l'endpoint ignore user_id en :
        1. Créant user2, qui n'est PAS dans le groupe (donc user1 ne peut pas accéder à ses sessions)
        2. Créant une session avec des modèles pour user2
        3. S'authentifiant en tant que user1 (qui est dans le groupe avec des modèles)
        4. Tentant de passer l'ID de user2 en paramètre de requête
        5. Vérifiant que la réponse contient les modèles de user1, pas ceux de user2 (prouvant que le paramètre ne peut pas contourner l'autorisation)
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Utilisateur 1 : formateur (dans le groupe)
        user1_doc = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        user1_id = str(user1_doc["_id"])

        # Garantit que user1 fait partie du groupe
        mongo_access.group_db.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$addToSet": {"membres": user1_id}}
        )

        # Création d'une session pour user1 avec des modèles précis
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Récupère les vrais IDs de modèles depuis la base (la préparation de test exige qu'au moins un modèle text existe)
        text_model = mongo_access.models_config_collection.find_one({"model_id": "gpt-4o-mini"})
        assert text_model is not None, "La fixture de test nécessite que gpt-4o-mini existe dans models_config"

        session1_payload = {
            "session_name": "User1 Group Session",
            "formateur_name": "Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": user1_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": [text_model["model_id"]]  # Uniquement des modèles text pour user1
        }

        create_res1 = client.post("/sessions/create_session", json=session1_payload, headers=headers)
        assert create_res1.status_code in [200, 201]
        session1_id = create_res1.json().get("id") or create_res1.json().get("_id")
        doc_tracker.track("sessions", session1_id)

        # Utilisateur 2 : création d'un second utilisateur qui n'est PAS dans le groupe (non autorisé)
        user2_id_obj = ObjectId()
        user2_email = f"test.user2.{ObjectId()}@test.com"
        user2_doc = {
            "_id": user2_id_obj,
            "email": user2_email,
            "password": hash_password("test_password_123"),
            "prenom": "User",
            "nom": "Two",
            "role": "etudiant",
            "organism_id": ID_ORG_TEST,
            "is_active": True
        }
        result = mongo_access.users_db.insert_one(user2_doc)
        user2_id = str(result.inserted_id)
        doc_tracker.track("users", user2_id)

        # IMPORTANT : ne PAS ajouter user2 au groupe (afin qu'il soit non autorisé)

        # Création d'un groupe SÉPARÉ pour user2
        separate_group_id = ObjectId()
        mongo_access.group_db.insert_one({
            "_id": separate_group_id,
            "organism_id": str(ID_ORG_TEST),  # champ réel du modèle Group (l'ancien "organization_id" n'existe pas)
            "membres": [user2_id],
            "nom": "User2 Only Group"
        })
        doc_tracker.track("group", str(separate_group_id))

        # Création d'une session pour user2 dans SON groupe avec des modèles DIFFÉRENTS
        # Récupère les vrais IDs de modèles pour user2 (image + vidéo, pas de text)
        image_model = mongo_access.models_config_collection.find_one({"model_id": "dall-e-3"})
        assert image_model is not None, "La fixture de test nécessite que dall-e-3 existe dans models_config"

        video_model = mongo_access.models_config_collection.find_one({"model_id": "amazon-nova-reel-1-0"})
        assert video_model is not None, "La fixture de test nécessite que amazon-nova-reel-1-0 existe dans models_config"

        session2_payload = {
            "session_name": "User2 Separate Session",
            "formateur_name": "Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": user1_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(separate_group_id),  # Groupe différent !
            "model_allocation": [image_model["model_id"], video_model["model_id"]]  # Image et vidéo (pas de text)
        }

        create_res2 = client.post("/sessions/create_session", json=session2_payload, headers=headers)
        assert create_res2.status_code in [200, 201]
        session2_id = create_res2.json().get("id") or create_res2.json().get("_id")
        doc_tracker.track("sessions", session2_id)

        # Test : authentification en tant que user1, tentative de passer l'ID de user2 en paramètre de requête
        user1_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        query_timestamp = (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")

        # Requête avec l'ID de user2 en paramètre (l'endpoint devrait l'ignorer)
        response = client.get(
            f"/sessions/available-models?timestamp={query_timestamp}&user_id={user2_id}",
            headers=user1_headers
        )

        assert response.status_code == 200
        data = response.json()

        # La réponse DOIT contenir les modèles de user1 (gpt-4o-mini, mistral-small = text uniquement)
        # PAS les modèles de user2 (dall-e-3, amazon-nova-reel-1-0 = image et vidéo dans un groupe séparé)
        # Cela prouve que le paramètre user_id ne peut pas être utilisé pour contourner l'autorisation par groupe

        # User1 devrait avoir des modèles text
        assert "text" in data, "User1 devrait avoir des modèles text issus de la session de son groupe"
        text_models = []
        for m in data["text"]:
            text_models.append(m["model_id"])
        assert "gpt-4o-mini" in text_models or "mistral-small" in text_models, \
            f"Modèles text de user1 attendus, obtenu {text_models}"

        # User1 ne devrait PAS avoir les modèles de user2 (dall-e-3, amazon-nova-reel-1-0)
        # Ils sont dans un groupe séparé auquel user1 n'appartient pas
        assert "dall-e-3" not in str(data), \
            f"Ne devrait pas contenir le modèle image de user2 (groupe différent) : {data}"
        assert "amazon-nova-reel-1-0" not in str(data), \
            f"Ne devrait pas contenir le modèle vidéo de user2 (groupe différent) : {data}"
