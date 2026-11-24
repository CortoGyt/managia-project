"""Tests des endpoints de sessions (création, lecture-modification-suppression, liste) et de
/sessions/available-models."""

from datetime import datetime, timedelta, timezone

import pytest
from app.core.security import hacher_mot_de_passe
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST
from bson import ObjectId


@pytest.mark.sessions
class TestGestionDesSessions:
    """Tests du cycle de vie des sessions : planification, listing et modification."""

    def test_superadmin_cree_une_session(self, client, tokens_de_connexion, suivi_documents, mongo_access):
        """Vérifie qu'une session peut être créée par le SuperAdmin."""
        # Utilise le SuperAdmin pour créer la session (le Formateur doit utiliser l'endpoint de clonage de modèle)
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        # Récupère l'ID du formateur depuis la base de données
        utilisateur_formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(utilisateur_formateur["_id"]) if utilisateur_formateur else "test-formateur-id"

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
        suivi_documents.suivre_document("sessions", session_id)
        assert data["session_name"] == "AI Workshop 2026"

    def test_cycle_lecture_modification_suppression_par_le_formateur(self, client, tokens_de_connexion, suivi_documents, mongo_access):
        """Test d'intégration pour la lecture, la mise à jour et la suppression d'une session précise."""
        # Utilise le SuperAdmin pour créer (le Formateur doit utiliser l'endpoint de clonage de modèle)
        create_headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        # Utilise le Formateur pour lire/mettre à jour/supprimer sa session assignée
        formateur_headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        # Récupère l'ID du formateur depuis la base de données
        utilisateur_formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(utilisateur_formateur["_id"]) if utilisateur_formateur else "test-formateur-id"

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
        suivi_documents.suivre_document("sessions", session_id)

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

    def test_creation_refusee_sans_authentification_ou_avec_une_date_invalide(self, client, tokens_de_connexion):
        """Vérifie les erreurs de validation pour des dates invalides ou une authentification manquante."""
        # Pas d'authentification
        res_no_auth = client.post("/sessions/create_session", data={"session_name": "Ghost"})
        assert res_no_auth.status_code in [401, 403]

        # Date invalide
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
        res_bad_date = client.post("/sessions/create_session", data={
            "session_name": "Bad Date",
            "start_time": "yesterday-at-noon"
        }, headers=headers)
        assert res_bad_date.status_code in [400, 422]

    def test_liste_des_sessions_renvoie_une_liste(self, client, tokens_de_connexion):
        """Vérifie que l'endpoint de liste fonctionne et renvoie une collection."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
        response = client.get("/sessions/all_session/", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)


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

    def test_modeles_disponibles_refuses_sans_jeton(self, client):
        """Vérifie que /available-models renvoie 401 sans jeton d'authentification."""
        response = client.get("/sessions/available-models")

        assert response.status_code == 401

    def test_modeles_disponibles_ignorent_l_identifiant_d_un_autre_utilisateur(self, client, tokens_de_connexion, suivi_documents, mongo_access):
        """Vérifie que /available-models ne peut pas être manipulé via le paramètre user_id pour accéder à des sessions non autorisées.

        Prouve que l'endpoint ignore user_id en :
        1. Créant user2, qui n'est PAS dans le groupe (donc user1 ne peut pas accéder à ses sessions)
        2. Créant une session avec des modèles pour user2
        3. S'authentifiant en tant que user1 (qui est dans le groupe avec des modèles)
        4. Tentant de passer l'ID de user2 en paramètre de requête
        5. Vérifiant que la réponse contient les modèles de user1, pas ceux de user2 (prouvant que le paramètre ne peut pas contourner l'autorisation)
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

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
        text_model = mongo_access.modeles_config_collection.find_one({"model_id": "gpt-4o-mini"})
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
        suivi_documents.suivre_document("sessions", session1_id)

        # Utilisateur 2 : création d'un second utilisateur qui n'est PAS dans le groupe (non autorisé)
        user2_id_obj = ObjectId()
        user2_email = f"test.user2.{ObjectId()}@test.com"
        user2_doc = {
            "_id": user2_id_obj,
            "email": user2_email,
            "password": hacher_mot_de_passe("test_password_123"),
            "prenom": "User",
            "nom": "Two",
            "role": "etudiant",
            "organism_id": ID_ORG_TEST,
            "is_active": True
        }
        result = mongo_access.users_db.insert_one(user2_doc)
        user2_id = str(result.inserted_id)
        suivi_documents.suivre_document("utilisateurs", user2_id)

        # IMPORTANT : ne PAS ajouter user2 au groupe (afin qu'il soit non autorisé)

        # Création d'un groupe SÉPARÉ pour user2
        separate_group_id = ObjectId()
        mongo_access.group_db.insert_one({
            "_id": separate_group_id,
            "organism_id": str(ID_ORG_TEST),  # champ réel du modèle Group (l'ancien "organization_id" n'existe pas)
            "membres": [user2_id],
            "nom": "User2 Only Group"
        })
        suivi_documents.suivre_document("groupe", str(separate_group_id))

        # Création d'une session pour user2 dans SON groupe avec des modèles DIFFÉRENTS
        # Récupère les vrais IDs de modèles pour user2 (image + vidéo, pas de text)
        image_model = mongo_access.modeles_config_collection.find_one({"model_id": "dall-e-3"})
        assert image_model is not None, "La fixture de test nécessite que dall-e-3 existe dans models_config"

        video_model = mongo_access.modeles_config_collection.find_one({"model_id": "amazon-nova-reel-1-0"})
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
        suivi_documents.suivre_document("sessions", session2_id)

        # Depuis que le formateur d'une session reçoit ses modèles, la session de user2 doit avoir un autre formateur
        mongo_access.sessions_collection.update_one(
            {"_id": ObjectId(session2_id)},
            {"$set": {"formateur_id": user2_id}}
        )

        # Test : authentification en tant que user1, tentative de passer l'ID de user2 en paramètre de requête
        user1_headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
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
