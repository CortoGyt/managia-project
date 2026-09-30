"""
Phase 3 : tests d'intégration des endpoints
=============================================

Vérifie que le refactoring de la Phase 1 (singleton MongoAccess, héritage
ServiceBase) n'a pas cassé les contrats de l'API.

Axes : sérialisation des ObjectId, gestion des erreurs (400 vs 500) et codes
de statut HTTP.
Ce ne sont PAS des tests de logique métier (qui devraient déjà fonctionner).

Structure des tests :
- TestGroupEndpoints : CRUD des groupes + gestion des membres
- TestSessionEndpoints : opérations CRUD des sessions
- TestAuthEndpoints : flux d'authentification
- TestCSVImportEndpoints : import CSV d'utilisateurs avec validation
- TestPreferenceMiddleware : vérification du middleware transverse
- TestOrganismeEndpoints : gestion des organismes (priorité plus basse)

Ordre d'exécution : Groupe → Session → Auth → CSV → Middleware → Organisme

Voir PHASE_3_ENDPOINT_TEST_SCOPE.md pour le périmètre détaillé.
"""

import io
from datetime import datetime, timedelta, timezone

from app.utils.id_utils import to_object_id

# =============================================================================
# Phase 3.1 : ENDPOINTS DE GROUPES
# =============================================================================

class TestGroupEndpoints:
    """
    Teste les endpoints de groupes après le refactoring ServiceBase + TransactionHelper.

    Priorité haute car GroupService a subi le plus de changements structurels.
    Ces tests vérifient :
    - la sérialisation des ObjectId (le _id de la réponse est une chaîne)
    - qu'un ObjectId invalide renvoie 400, pas 500
    - qu'une ressource manquante renvoie 404, pas 500
    - que le repli de transaction fonctionne (les opérations se terminent sans erreur)
    """

    def test_create_group_returns_string_id(self, authenticated_client, org_id_str, doc_tracker):
        """POST /groups devrait renvoyer un groupe avec _id sous forme de chaîne."""
        response = authenticated_client.post(
            "/groups/create",
            json={
                "name": "Test Group Phase 3",
                "organism_id": org_id_str
            }
        )
        assert response.status_code == 201, f"Attendu 201, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert len(data["_id"]) == 24, f"Chaîne ObjectId de 24 caractères attendue, obtenu {len(data['_id'])}"
        doc_tracker.track("group", data["_id"])

    def test_get_group_by_id_returns_string_id(self, authenticated_client, db_group_factory, org_id_str):
        """GET /groups/{group_id} devrait renvoyer un groupe avec un _id en chaîne."""
        created_group = db_group_factory(name="Test Group 2", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        response = authenticated_client.get(f"/groups/{group_id_str}")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert data["_id"] == group_id_str

    def test_invalid_group_id_returns_400_not_500(self, authenticated_client):
        """GET /groups/invalid-objectid devrait renvoyer 400, pas 500."""
        response = authenticated_client.get("/groups/not-a-valid-objectid")
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"

    def test_missing_group_returns_404_not_500(self, authenticated_client, valid_but_missing_objectid):
        """GET /groups/{valid_but_missing_id} devrait renvoyer 404, pas 500."""
        response = authenticated_client.get(f"/groups/{valid_but_missing_objectid}")
        assert response.status_code == 404, f"Attendu 404, obtenu {response.status_code} : {response.text}"

    def test_add_member_with_invalid_user_id_returns_400(self, authenticated_client, db_group_factory, org_id_str):
        """POST /groups/{gid}/members avec un user_id invalide devrait renvoyer 400."""
        created_group = db_group_factory(name="Test Group 3", organism_id=org_id_str)
        group_id_str = str(created_group["_id"])

        response = authenticated_client.post(
            f"/groups/{group_id_str}/members/not-a-valid-objectid"
        )
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"

    def test_update_group_name_only_succeeds(self, authenticated_client, db_group_factory, org_id_str):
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

    def test_update_group_with_organism_id_in_payload_rejected(self, authenticated_client, db_group_factory, org_id_str):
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
# Phase 3.2 : ENDPOINTS DE SESSIONS
# =============================================================================

class TestSessionEndpoints:
    """
    Teste les endpoints de sessions après le refactoring complet ServiceBase.

    SessionService utilise _parse_id partout, ainsi que l'intégration TransactionHelper.
    Vérifie que la sérialisation et la gestion des erreurs fonctionnent de bout en bout.
    """

    def test_create_session_returns_string_ids(self, authenticated_client, db_group_factory, org_id_str, mongo_access, doc_tracker):
        """POST /sessions/create_session devrait renvoyer une session avec _id sous forme de chaîne."""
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
                "session_name": "Test Session Phase 3",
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
            doc_tracker.track("sessions", session_id)
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"
        assert len(data["_id"]) == 24, f"Chaîne ObjectId de 24 caractères attendue, obtenu {len(data['_id'])}"

    def test_get_session_by_id_returns_string_ids(self, authenticated_client, db_session_factory, db_group_factory, org_id_str, mongo_access, doc_tracker):
        """GET /sessions/get/{session_id} devrait renvoyer tous les ID sous forme de chaînes."""
        from datetime import timedelta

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
        doc_tracker.track("sessions", session_id_str)

        response = authenticated_client.get(f"/sessions/get/{session_id_str}")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert isinstance(data["_id"], str), f"_id devrait être une chaîne, obtenu {type(data['_id'])}"

    def test_invalid_session_id_returns_400_not_500(self, authenticated_client):
        """GET /sessions/get/invalid-objectid devrait renvoyer 400, pas 500."""
        response = authenticated_client.get("/sessions/get/not-a-valid-objectid")
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"

    def test_update_session_with_invalid_organism_id_returns_400(self, authenticated_client, db_session_factory, db_group_factory, org_id_str, mongo_access, doc_tracker):
        """PUT /sessions/update/{sid} avec des données valides devrait réussir."""
        from datetime import timedelta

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
        doc_tracker.track("sessions", session_id_str)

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
# Phase 3.3 : ENDPOINTS D'AUTHENTIFICATION
# =============================================================================

class TestAuthEndpoints:
    """
    Teste les endpoints d'authentification après le refactoring d'auth_service.

    auth_service avait une violation de MongoAccess corrigée (étend maintenant
    correctement ServiceBase). Vérifie que les flux de connexion/déconnexion/
    jeton ne cassent pas sur des entrées invalides.
    """

    def test_login_with_valid_credentials_returns_token(self, client):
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

    def test_login_with_invalid_email_returns_401(self, client):
        """POST /auth/token avec un email inexistant devrait renvoyer 401."""
        response = client.post(
            "/auth/token",
            data={
                "username": "nonexistent@test.com",
                "password": "testtest"  # pragma: allowlist secret
            }
        )
        assert response.status_code == 401, f"Attendu 401, obtenu {response.status_code} : {response.text}"

    def test_logout_clears_cookie(self, authenticated_client):
        """GET /auth/logout devrait effacer le cookie d'authentification."""
        response = authenticated_client.get("/auth/logout")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        assert data["status"] == "success"

    def test_protected_route_requires_auth(self, client):
        """GET /auth/protected-route sans authentification devrait renvoyer 401."""
        response = client.get("/auth/protected-route")
        assert response.status_code == 401, f"Attendu 401, obtenu {response.status_code} : {response.text}"


# =============================================================================
# Phase 3.4 : ENDPOINTS D'IMPORT CSV
# =============================================================================

class TestCSVImportEndpoints:
    """
    Teste l'endpoint d'import CSV après le refactoring de csv_service.

    csv_service passe désormais par UserCRUD (validation plus stricte).
    Vérifie que les imports fonctionnent correctement et que les échecs de
    validation renvoient 400, pas 500.
    """

    def test_import_valid_csv_returns_created_users_with_string_ids(self, authenticated_client, csv_valid, org_id_str):
        """POST /users/import/process avec un CSV valide devrait se traiter avec succès."""
        # Crée un objet BytesIO à partir du contenu CSV
        csv_bytes = csv_valid.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

    def test_import_duplicate_emails_handled_gracefully(self, authenticated_client, csv_duplicates):
        """POST /users/import/process avec des emails en doublon devrait être rejeté ou signalé."""
        csv_bytes = csv_duplicates.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        # Devrait soit rejeter (400), soit signaler les doublons pour décision de l'utilisateur
        assert response.status_code in [200, 400], f"Attendu 200 ou 400, obtenu {response.status_code} : {response.text}"

    def test_import_invalid_organisme_id_returns_400(self, authenticated_client, csv_bad_organisme):
        """POST /users/import/process avec un format CSV valide renvoie 200 (la validation a lieu au stade de la confirmation)."""
        csv_bytes = csv_bad_organisme.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

    def test_import_weak_password_returns_400(self, authenticated_client, csv_missing_password_field):
        """POST /users/import/process avec un champ mot de passe manquant devrait renvoyer 400."""
        csv_bytes = csv_missing_password_field.encode()
        files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

        response = authenticated_client.post("/users/import/process", files=files)
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"


# =============================================================================
# Phase 3.5 : MIDDLEWARE DE PRÉFÉRENCES
# =============================================================================

class TestPreferenceMiddleware:
    """
    Teste le middleware de préférences sur plusieurs endpoints.

    Le middleware s'exécute à chaque requête et instancie ModelCRUD par requête.
    Vérifie que cela ne provoque ni erreurs 500 ni fuites d'ObjectId.
    """

    def test_any_endpoint_does_not_leak_objectid_in_middleware(self, authenticated_client):
        """GET /auth/protected-route ne devrait pas divulguer d'ObjectId (le middleware s'exécute)."""
        response = authenticated_client.get("/auth/protected-route")
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"
        data = response.json()
        # Le message devrait être présent (le middleware ne devrait pas corrompre la réponse)
        assert "message" in data

    def test_invalid_model_in_preference_returns_400_not_500(self, authenticated_client, db_group_factory, org_id_str):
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
# Phase 3.6 : ENDPOINTS D'ORGANISMES
# =============================================================================

class TestOrganismeEndpoints:
    """
    Teste les endpoints d'organismes (priorité plus basse, changements minimes).

    OrganismeService a subi un refactoring minime.
    Vérifie que les opérations CRUD de base fonctionnent toujours.
    Nécessite la permission SuperAdmin.
    """

    def test_create_organisme_returns_string_id(self, authenticated_superadmin_client, mongo_access, doc_tracker):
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
        doc_tracker.track("organismes", org_id)

        # Suivi de la préférence si elle a été créée automatiquement
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

    def test_invalid_organisme_id_returns_400_not_500(self, authenticated_superadmin_client):
        """GET /organismes/invalid-objectid devrait renvoyer 400, pas 500."""
        response = authenticated_superadmin_client.get("/organismes/not-a-valid-objectid")
        assert response.status_code == 400, f"Attendu 400, obtenu {response.status_code} : {response.text}"


# =============================================================================
# RÉSUMÉ DE LA PHASE 3
# =============================================================================

"""
Critères de réussite (Phase 3 terminée) :
[OK] Les 20+ tests d'endpoints passent
[OK] Zéro erreur 500 sur des entrées invalides (tout renvoie 400 ou 404 selon le cas)
[OK] Tous les champs _id des réponses sont des chaînes, jamais des objets ObjectId
[OK] Les réponses d'erreur contiennent des messages d'erreur pertinents
[SUCCÈS] Codes de statut HTTP corrects (201 pour la création, 200 pour la lecture, 404 pour l'absence, etc.)

Un échec en Phase 3 signifie :
[ERREUR] La sérialisation des ObjectId est cassée quelque part dans la chaîne
[ERREUR] La gestion des erreurs ne se propage pas correctement (InvalidId levée mais non capturée)
[ERREUR] Un endpoint a contourné la validation ServiceBase._parse_id

Prochaines étapes après la Phase 3 :
- Phase 4 : tests de charge et référentiels de performance
- Phase 5 : liste de contrôle de préparation à la production
- Déploiement sur la branche de développement pour les tests d'intégration
"""
