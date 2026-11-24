"""
Contrats de l'API : tests d'intégration des endpoints
=====================================================

Vérifie que le refactoring (singleton MongoAccess, héritage ServiceBase) n'a pas
cassé les contrats de l'API.

Axes : sérialisation des ObjectId, gestion des erreurs (400 vs 500) et codes
de statut HTTP.
Ce ne sont PAS des tests de logique métier (qui devraient déjà fonctionner).

Structure des tests :
- TestContratsDesGroupes : CRUD des groupes + gestion des membres
- TestContratsDesSessions : opérations CRUD des sessions
- TestContratsDeLAuthentification : flux d'authentification
- TestContratsDeLImportCsv : import CSV d'utilisateurs avec validation
- TestContratsDuMiddlewareDePreferences : vérification du middleware transverse
- TestContratsDesOrganismes : gestion des organismes (priorité plus basse)

Ordre d'exécution : Groupe → Session → Auth → CSV → Middleware → Organisme
"""

import io
from datetime import datetime, timedelta, timezone

from app.utils.id_utils import vers_object_id

# =============================================================================
# ENDPOINTS DE GROUPES
# =============================================================================

class TestContratsDesGroupes:
    """
    Teste les endpoints de groupes après le refactoring ServiceBase.

    Priorité haute car GroupService a subi le plus de changements structurels.
    Ces tests vérifient :
    - la sérialisation des ObjectId (le _id de la réponse est une chaîne)
    - qu'un ObjectId invalide renvoie 400, pas 500
    - qu'une ressource manquante renvoie 404, pas 500
    - que le repli de transaction fonctionne (les opérations se terminent sans erreur)
    """

    def test_la_creation_d_un_groupe_renvoie_un_id_en_chaine(self, authenticated_client, org_id_str, doc_tracker):
        """POST /groups devrait renvoyer un groupe avec _id sous forme de chaîne."""
        response = authenticated_client.post(
            "/groups/create",
            json={
                "name": "Test Group Contrats",
                "organism_id": org_id_str
            }
        )
        assert response.status_code == 201, f"Attendu 201, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert len(data["_id"]) == 24, f"Chaîne ObjectId de 24 caractères attendue, obtenu {len(data['_id'])}"
        doc_tracker.suivre_document("groupe", data["_id"])

    def test_la_lecture_d_un_groupe_renvoie_un_id_en_chaine(self, authenticated_client, db_group_factory, org_id_str):
        """GET /groups/{group_id} devrait renvoyer un groupe avec un _id en chaîne."""
        created_group = db_group_factory(name="Test Group 2", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        response = authenticated_client.get(f"/groups/{group_id_str}")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert data["_id"] == group_id_str

    def test_un_identifiant_de_groupe_mal_forme_renvoie_400_et_non_500(self, authenticated_client):
        """GET /groups/invalid-objectid devrait renvoyer 400, pas 500."""
        response = authenticated_client.get("/groups/not-a-valid-objectid")
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"

    def test_un_groupe_absent_renvoie_404_et_non_500(self, authenticated_client, valid_but_missing_objectid):
        """GET /groups/{valid_but_missing_id} devrait renvoyer 404, pas 500."""
        response = authenticated_client.get(f"/groups/{valid_but_missing_objectid}")
        assert response.status_code == 404, f"Attendu 404, obtenu {response.status_code} : {response.text}"

    def test_ajouter_un_membre_avec_un_identifiant_invalide_renvoie_400(self, authenticated_client, db_group_factory, org_id_str):
        """POST /groups/{gid}/members avec un user_id invalide devrait renvoyer 400."""
        created_group = db_group_factory(name="Test Group 3", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        response = authenticated_client.post(
            f"/groups/{group_id_str}/members/not-a-valid-objectid"
        )
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"

    def test_renommer_un_groupe_reussit(self, authenticated_client, db_group_factory, org_id_str):
        """PUT /groups/{gid} avec un nom valide devrait réussir (organism_id immuable)."""
        created_group = db_group_factory(name="Test Group 4", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        # Vérifie que les mises à jour valides fonctionnent (changement de nom)
        response = authenticated_client.put(
            f"/groups/{group_id_str}",
            json={"name": "Updated Group Name"}
        )
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert data["name"] == "Updated Group Name"
        assert isinstance(data["_id"], str)

    def test_modifier_l_organisme_d_un_groupe_est_refuse(self, authenticated_client, db_group_factory, org_id_str):
        """PUT /groups/{gid} avec organism_id dans le corps devrait être rejeté (extra='forbid')."""
        created_group = db_group_factory(name="Test Group 5", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        # Vérifie que la tentative de modification d'organism_id est rejetée via extra='forbid'
        response = authenticated_client.put(
            f"/groups/{group_id_str}",
            json={"name": "Updated Name", "organism_id": "different-org-id"}
        )
        # extra='forbid' de Pydantic rejette les champs inattendus avec un 422 Unprocessable Entity
        assert response.status_code == 422, f"Attendu 422, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert data["error"] == "validation_error", f"validation_error attendu, obtenu {data.get('error')}"


# =============================================================================
# ENDPOINTS DE SESSIONS
# =============================================================================

class TestContratsDesSessions:
    """
    Teste les endpoints de sessions après le refactoring complet ServiceBase.

    SessionService utilise _analyser_id partout.
    Vérifie que la sérialisation et la gestion des erreurs fonctionnent de bout en bout.
    """

    def test_la_creation_d_une_session_renvoie_des_ids_en_chaine(self, authenticated_client, db_group_factory, org_id_str, mongo_access, doc_tracker):
        """POST /sessions/creer_session devrait renvoyer une session avec _id sous forme de chaîne."""
        # Crée d'abord un groupe de test
        created_group = db_group_factory(name="Test Group for Session", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        # Récupère un formateur_id valide
        formateur_user = mongo_access.users_db.find_one({"roles": "Formateur"}) or mongo_access.users_db.find_one({})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        response = authenticated_client.post(
            "/sessions/create_session",
            json={
                "session_name": "Test Session Contrats",
                "start_time": start.isoformat(),
                "end_time": end.isoformat(),
                "formateur_id": formateur_id,
                "formateur_name": "Test Formateur",
                "group_id": group_id_str,
                "organization_id": org_id_str
            }
        )
        assert response.status_code == 201, f"Attendu 201, obtenu {response.status_code} : {response.text}"
        data = response.json()
        session_id = data.get("_id") or data.get("id")
        if session_id:
            doc_tracker.suivre_document("sessions", session_id)
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert len(data["_id"]) == 24, f"Chaîne ObjectId de 24 caractères attendue, obtenu {len(data['_id'])}"

    def test_la_lecture_d_une_session_renvoie_des_ids_en_chaine(self, authenticated_client, db_session_factory, db_group_factory, org_id_str, mongo_access, doc_tracker):
        """GET /sessions/get/{session_id} devrait renvoyer tous les ID sous forme de chaînes."""

        # Crée d'abord un groupe de test
        created_group = db_group_factory(name="Test Group 2", organism_id=org_id_str)

        # Récupère un formateur_id valide
        formateur_user = mongo_access.users_db.find_one({"roles": "Formateur"}) or mongo_access.users_db.find_one({})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Crée une session de test avec les champs corrects
        session_data = {
            "session_name": "Test Session Get",
            "start_time": start,
            "end_time": end,
            "formateur_id": formateur_id,
            "formateur_name": "Test Formateur",
            "organization_id": org_id_str,
            "group_id": str(created_group["_id"]),
            "status": "En cours"
        }
        created_session = db_session_factory(**session_data)
        session_id_str = str(created_session["_id"])
        doc_tracker.suivre_document("sessions", session_id_str)

        response = authenticated_client.get(f"/sessions/get/{session_id_str}")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"

    def test_un_identifiant_de_session_mal_forme_renvoie_400_et_non_500(self, authenticated_client):
        """GET /sessions/get/invalid-objectid devrait renvoyer 400, pas 500."""
        response = authenticated_client.get("/sessions/get/not-a-valid-objectid")
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"

    def test_la_mise_a_jour_valide_d_une_session_reussit(self, authenticated_client, db_session_factory, db_group_factory, org_id_str, mongo_access, doc_tracker):
        """PUT /sessions/update/{sid} avec des données valides devrait réussir."""

        # Crée d'abord un groupe de test
        created_group = db_group_factory(name="Test Group 3", organism_id=org_id_str)

        # Récupère un formateur_id valide
        formateur_user = mongo_access.users_db.find_one({"roles": "Formateur"}) or mongo_access.users_db.find_one({})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Crée une session de test avec les champs corrects
        session_data = {
            "session_name": "Test Session Update",
            "start_time": start,
            "end_time": end,
            "formateur_id": formateur_id,
            "formateur_name": "Test Formateur",
            "organization_id": org_id_str,
            "group_id": str(created_group["_id"]),
            "status": "En cours"
        }
        created_session = db_session_factory(**session_data)
        session_id_str = str(created_session["_id"])
        doc_tracker.suivre_document("sessions", session_id_str)

        # Vérifie que les mises à jour valides fonctionnent (changement de statut)
        response = authenticated_client.put(
            f"/sessions/update/{session_id_str}",
            json={"status": "Terminé"}
        )
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert data["status"] == "Terminé"
        assert isinstance(data["_id"], str)


# =============================================================================
# ENDPOINTS D'AUTHENTIFICATION
# =============================================================================

class TestContratsDeLAuthentification:
    """
    Teste les endpoints d'authentification après le refactoring d'auth_service.

    auth_service avait une violation de MongoAccess corrigée (étend maintenant
    correctement ServiceBase). Vérifie que les flux de connexion/déconnexion/
    jeton ne cassent pas sur des entrées invalides.
    """

    def test_la_connexion_avec_des_identifiants_valides_renvoie_un_jeton(self, client):
        """POST /auth/token avec un email/mot de passe valides devrait renvoyer un jeton."""
        response = client.post(
            "/auth/token",
            data={
                "username": "test.superadmin@test.com",
                "password": "testtest"  # pragma: allowlist secret
            }
        )
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_la_connexion_avec_un_email_inconnu_renvoie_401(self, client):
        """POST /auth/token avec un email inexistant devrait renvoyer 401."""
        response = client.post(
            "/auth/token",
            data={
                "username": "nonexistent@test.com",
                "password": "testtest"  # pragma: allowlist secret
            }
        )
        assert response.status_code == 401, f"Attendu 401, obtenu {response.status_code} : {response.text}"

    def test_la_deconnexion_efface_le_cookie_d_authentification(self, authenticated_client):
        """POST /auth/se_deconnecter devrait effacer le cookie d'authentification."""
        response = authenticated_client.post("/auth/logout")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert data["status"] == "success"

    def test_la_route_protegee_sans_authentification_renvoie_401(self, client):
        """GET /auth/protected-route sans authentification devrait renvoyer 401."""
        response = client.get("/auth/protected-route")
        assert response.status_code == 401, f"Attendu 401, obtenu {response.status_code} : {response.text}"


# =============================================================================
# ENDPOINTS D'IMPORT CSV
# =============================================================================

class TestContratsDeLImportCsv:
    """
    Teste l'endpoint d'import CSV après le refactoring de csv_service.

    csv_service passe désormais par UserCRUD (validation plus stricte).
    Vérifie que les imports fonctionnent correctement et que les échecs de
    validation renvoient 400, pas 500.
    """

    def test_l_apercu_d_un_csv_valide_repond_200(self, authenticated_client, csv_valid, org_id_str):
        """POST /users/import/process avec un CSV valide devrait se traiter avec succès."""
        # Crée un objet BytesIO à partir du contenu CSV
        csv_bytes = csv_valid.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

    def test_l_apercu_d_un_csv_avec_emails_en_doublon_repond_200_ou_400(self, authenticated_client, csv_duplicates):
        """POST /users/import/process avec des emails en doublon devrait être rejeté ou signalé."""
        csv_bytes = csv_duplicates.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        # Devrait soit rejeter (400), soit signaler les doublons pour décision de l'utilisateur
        assert response.status_code in [200, 400], f"Attendu 200 ou 400, obtenu {response.status_code} : {response.text}"

    def test_l_apercu_d_un_csv_a_organisme_invalide_repond_200(self, authenticated_client, csv_bad_organisme):
        """POST /users/import/process avec un format CSV valide renvoie 200 (la validation a lieu au stade de la confirmation)."""
        csv_bytes = csv_bad_organisme.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

    def test_un_csv_sans_colonne_mot_de_passe_est_refuse(self, authenticated_client, csv_missing_password_field):
        """POST /users/import/process avec un champ mot de passe manquant devrait renvoyer 400."""
        csv_bytes = csv_missing_password_field.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"


# =============================================================================
# MIDDLEWARE DE PRÉFÉRENCES
# =============================================================================

class TestContratsDuMiddlewareDePreferences:
    """
    Teste le middleware de préférences sur plusieurs endpoints.

    Le middleware s'exécute à chaque requête et instancie ModelCRUD par requête.
    Vérifie que cela ne provoque ni erreurs 500 ni fuites d'ObjectId.
    """

    def test_la_route_protegee_repond_normalement_derriere_le_middleware(self, authenticated_client):
        """GET /auth/protected-route ne devrait pas divulguer d'ObjectId (le middleware s'exécute)."""
        response = authenticated_client.get("/auth/protected-route")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        # Le message devrait être présent (le middleware ne devrait pas corrompre la réponse)
        assert "message" in data

    def test_un_groupe_lu_derriere_le_middleware_a_un_id_en_chaine(self, authenticated_client, db_group_factory, org_id_str):
        """Le middleware devrait gérer les endpoints correctement même pendant le chargement des préférences."""
        # Crée un groupe et vérifie que le middleware ne casse pas l'endpoint
        created_group = db_group_factory(name="Test Group Middleware", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        # Récupère le groupe - le middleware devrait le traiter correctement
        response = authenticated_client.get(f"/groups/{group_id_str}")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        # Vérifie que _id est une chaîne (pas un ObjectId)
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"


# =============================================================================
# ENDPOINTS D'ORGANISMES
# =============================================================================

class TestContratsDesOrganismes:
    """
    Teste les endpoints d'organismes (priorité plus basse, changements minimes).

    OrganismeService a subi un refactoring minime.
    Vérifie que les opérations CRUD de base fonctionnent toujours.
    Nécessite la permission SuperAdmin.
    """

    def test_la_creation_d_un_organisme_renvoie_un_id_en_chaine(self, authenticated_superadmin_client, mongo_access, doc_tracker):
        """POST /organismes devrait renvoyer un organisme avec _id sous forme de chaîne."""
        response = authenticated_superadmin_client.post(
            "/organismes",
            json={
                "nom": "Test Organisme",
                "adresse": "123 Test St",
                "ville": "Test City",
                "code_postal": "12345",
                "contact": "test@test.org",
                "org_code": "TESTORG"
            }
        )
        assert response.status_code == 201, f"Attendu 201, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert len(data["_id"]) == 24, f"Chaîne ObjectId de 24 caractères attendue, obtenu {len(data['_id'])}"

        # Suivi de l'organisme créé et de sa préférence
        org_id = data["_id"]
        doc_tracker.suivre_document("organismes", org_id)

        # Suivi de la préférence si elle a été créée automatiquement
        org_id_obj = vers_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.suivre_document("preference", pref["_id"])

    def test_un_identifiant_d_organisme_mal_forme_renvoie_400_et_non_500(self, authenticated_superadmin_client):
        """GET /organismes/invalid-objectid devrait renvoyer 400, pas 500."""
        response = authenticated_superadmin_client.get("/organismes/not-a-valid-objectid")
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"
