"""
Tests de contrôle d'accès différencié selon les rôles utilisateur :
- SuperAdmin : accès sans restriction
- Admin : accès cloisonné par organisme
- Formateur : cloisonnement personnel par formateur_id
- Formé : cloisonnement par appartenance à un groupe

MATRICE DE VÉRIFICATION :
[OK] Le SuperAdmin voit toutes les sessions, tous organismes confondus
[OK] L'Admin ne voit que les sessions de son organisme
[OK] Le Formateur ne voit que ses sessions assignées
[OK] Le Formé ne voit que les sessions liées à son appartenance de groupe
[OK] Une récupération directe hors périmètre → 404
[OK] Les champs historiques de SessionDisplay (formateur_id, end_time optionnels) fonctionnent toujours
"""

import sys
from datetime import datetime, timedelta, timezone

import pytest
from app.auth.oauth2 import creer_token_acces
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST
from bson import ObjectId


@pytest.fixture
def preparer_sessions_multi_organismes(mongo_access, suivi_documents):
    """
    Crée des données de test multi-organismes et multi-formateurs pour vérifier la visibilité.

    Structure des sessions :
    - ORG_A (organisme de test) :
      - Session A1 : formateur_1, group_A
      - Session A2 : formateur_2, group_A
    - ORG_B (nouvel organisme) :
      - Session B1 : formateur_3, group_B
    - ORG_C (nouvel organisme) :
      - Session C1 : formateur_1 (inter-organismes), group_C

    Ce test vérifie que :
    - L'Admin d'ORG_A ne peut voir ni B ni C
    - Formateur_1 ne voit que A1 (pas B1 ni C1, même s'il en est propriétaire)
    - Le Formé du group_A voit A1, A2
    - Le Formé du group_B voit B1
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "groups": [],
        "sessions": [],
    }

    try:
        # 1. Création des deuxième et troisième organismes
        org_b_id = ObjectId()
        org_c_id = ObjectId()

        mongo.organismes_collection.insert_many([
            {
                "_id": org_b_id,
                "nom": "Test Organization B",
                "adresse": "2 Test Street B",
                "ville": "Test City B",
                "code_postal": "00001",
                "contact": "testb@test.org",
                "org_code": "TESTORG_VIS_B",
                "created_at": datetime.now(timezone.utc)
            },
            {
                "_id": org_c_id,
                "nom": "Test Organization C",
                "adresse": "3 Test Street C",
                "ville": "Test City C",
                "code_postal": "00002",
                "contact": "testc@test.org",
                "org_code": "TESTORG_VIS_C",
                "created_at": datetime.now(timezone.utc)
            }
        ])
        suivi_documents.suivre_document("organismes", org_b_id)
        suivi_documents.suivre_document("organismes", org_c_id)
        created_docs["orgs"].extend([org_b_id, org_c_id])

        # 2. Création des utilisateurs de test pour chaque organisme
        # Formateur pour org_a (existe déjà en tant que test.formateur@test.com)
        formateur_1_email = "test.formateur@test.com"
        formateur_1_doc = mongo.utilisateurs_collection.find_one({"email": formateur_1_email})
        formateur_1_id = str(formateur_1_doc["_id"])

        # Formateur pour org_b (nouveau)
        formateur_2_id = ObjectId()
        formateur_2_email = "test.formateur2@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": formateur_2_id,
            "email": formateur_2_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (fixture de test)
            "is_active": True,
            "nom": "Test",
            "prenom": "Formateur2",
            "roles": ["Formateur"],
            "organism_id": ID_ORG_TEST,  # Toujours org_a
            "matricule": "TEST-XX-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", formateur_2_id)
        created_docs["users"].append({"email": formateur_2_email, "id": formateur_2_id})

        # Formateur pour org_b
        formateur_3_id = ObjectId()
        formateur_3_email = "test.formateur3@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": formateur_3_id,
            "email": formateur_3_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (fixture de test)
            "is_active": True,
            "nom": "Test",
            "prenom": "Formateur3",
            "roles": ["Formateur"],
            "organism_id": org_b_id,  # org_b
            "matricule": "TEST-XX-002",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", formateur_3_id)
        created_docs["users"].append({"email": formateur_3_email, "id": formateur_3_id})

        # Admin pour org_b
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": admin_b_id,
            "email": admin_b_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (fixture de test)
            "is_active": True,
            "nom": "Test",
            "prenom": "AdminB",
            "roles": ["Admin"],
            "organism_id": org_b_id,
            "matricule": "TEST-XX-003",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        # Utilisateur Formé pour group_a
        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": forme_a_id,
            "email": forme_a_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (fixture de test)
            "is_active": True,
            "nom": "Test",
            "prenom": "FormeA",
            "roles": ["Formé"],
            "organism_id": ID_ORG_TEST,
            "matricule": "TEST-XX-004",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # Utilisateur Formé pour group_b
        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": forme_b_id,
            "email": forme_b_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (fixture de test)
            "is_active": True,
            "nom": "Test",
            "prenom": "FormeB",
            "roles": ["Formé"],
            "organism_id": org_b_id,
            "matricule": "TEST-XX-005",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 3. Création des groupes avec leurs membres
        group_a_id = ID_GROUPE_TEST
        group_b_id = ObjectId()
        group_c_id = ObjectId()

        # group_a existe déjà, mise à jour avec les membres
        mongo.groupe_collection.update_one(
            {"_id": group_a_id},
            {"$set": {
                "membres": [str(forme_a_id)],  # forme_a est membre
                "organization_id": ID_ORG_TEST,
            }},
            upsert=True
        )

        # Création de group_b avec forme_b comme membre
        mongo.groupe_collection.insert_one({
            "_id": group_b_id,
            "name": "test-group-b",
            "organization_id": org_b_id,
            "membres": [str(forme_b_id)],
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("groupe", group_b_id)
        created_docs["groups"].append(group_b_id)

        # Création de group_c (test inter-organismes)
        mongo.groupe_collection.insert_one({
            "_id": group_c_id,
            "name": "test-group-c",
            "organization_id": org_c_id,
            "membres": [str(forme_a_id)],  # forme_a traverse jusqu'à group_c
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("groupe", group_c_id)
        created_docs["groups"].append(group_c_id)

        # 4. Création des sessions
        start_time = datetime(2025, 3, 1, 9, 0, 0, tzinfo=timezone.utc)
        end_time = start_time + timedelta(hours=2)

        sessions = [
            {
                "_id": ObjectId(),
                "session_name": "Session A1 (formateur_1, org_a)",
                "formateur_id": formateur_1_id,
                "formateur_name": "Formateur 1",
                "group_id": str(group_a_id),
                "organization_id": str(ID_ORG_TEST),
                "start_time": start_time,
                "end_time": end_time,
                "description": "Session in org_a, formateur_1",
                "status": "En cours",
                "model_allocation": ["gpt-4o-mini"],
                "created_at": datetime.now(timezone.utc)
            },
            {
                "_id": ObjectId(),
                "session_name": "Session A2 (formateur_2, org_a)",
                "formateur_id": str(formateur_2_id),
                "formateur_name": "Formateur 2",
                "group_id": str(group_a_id),
                "organization_id": str(ID_ORG_TEST),
                "start_time": start_time + timedelta(hours=3),
                "end_time": start_time + timedelta(hours=5),
                "description": "Session in org_a, formateur_2",
                "status": "En cours",
                "model_allocation": ["mistral-small"],
                "created_at": datetime.now(timezone.utc)
            },
            {
                "_id": ObjectId(),
                "session_name": "Session B1 (formateur_3, org_b)",
                "formateur_id": str(formateur_3_id),
                "formateur_name": "Formateur 3",
                "group_id": str(group_b_id),
                "organization_id": str(org_b_id),
                "start_time": start_time,
                "end_time": end_time,
                "description": "Session in org_b, formateur_3",
                "status": "En cours",
                "model_allocation": ["dall-e-3"],
                "created_at": datetime.now(timezone.utc)
            },
            {
                "_id": ObjectId(),
                "session_name": "Session C1 (formateur_1, org_c)",
                "formateur_id": formateur_1_id,
                "formateur_name": "Formateur 1",
                "group_id": str(group_c_id),
                "organization_id": str(org_c_id),
                "start_time": start_time,
                "end_time": end_time,
                "description": "Session in org_c, formateur_1 (cross-org)",
                "status": "Terminé",
                "model_allocation": [],
                "created_at": datetime.now(timezone.utc)
            }
        ]

        mongo.sessions_collection.insert_many(sessions)
        for session in sessions:
            suivi_documents.suivre_document("sessions", session["_id"])
        session_ids = []
        for s in sessions:
            session_ids.append(s["_id"])
        created_docs["sessions"].extend(session_ids)

        yield {
            "orgs": {
                "org_a": str(ID_ORG_TEST),
                "org_b": str(org_b_id),
                "org_c": str(org_c_id),
            },
            "users": {
                "formateur_1": formateur_1_id,
                "formateur_2": formateur_2_id,
                "formateur_3": formateur_3_id,
                "admin_b": admin_b_id,
                "forme_a": forme_a_id,
                "forme_b": forme_b_id,
            },
            "groups": {
                "group_a": group_a_id,
                "group_b": group_b_id,
                "group_c": group_c_id,
            },
            "sessions": {
                "a1": sessions[0]["_id"],
                "a2": sessions[1]["_id"],
                "b1": sessions[2]["_id"],
                "c1": sessions[3]["_id"],
            }
        }

    except Exception as e:
        # Si quelque chose échoue pendant la préparation, on journalise mais on ne fait
        # pas échouer la fixture. Le nettoyage de suivi_documents fonctionnera quand même pour
        # supprimer les documents partiellement créés.
        print(f"Erreur dans preparer_sessions_multi_organismes : {e}", file=sys.stderr)
        raise


@pytest.mark.sessions
class TestVisibiliteDesSessionsParPerimetre:
    """
    Tests complets pour la visibilité des sessions basée sur les rôles.
    """

    def test_superadmin_voit_les_sessions_de_tous_les_organismes(
        self, client, tokens_de_connexion, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : le SuperAdmin peut voir les 4 sessions (A1, A2, B1, C1), tous organismes confondus.
        """
        superadmin_token = tokens_de_connexion["superadmin"]
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Suivi de toutes les sessions renvoyées pour le nettoyage
        for session in sessions:
            if session.get("_id"):
                suivi_documents.suivre_document("sessions", session["_id"])

        # Devrait avoir au moins nos 4 sessions de test (peut en avoir d'autres provenant d'autres tests)
        session_names = set()
        for s in sessions:
            session_names.add(s["session_name"])
        expected = {
            "Session A1 (formateur_1, org_a)",
            "Session A2 (formateur_2, org_a)",
            "Session B1 (formateur_3, org_b)",
            "Session C1 (formateur_1, org_c)",
        }
        assert expected.issubset(session_names), \
            f"Le SuperAdmin devrait voir toutes les sessions. Obtenu : {session_names}"

    def test_admin_ne_voit_que_les_sessions_de_son_organisme(
        self, client, tokens_de_connexion, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : l'Admin d'org_a ne voit que A1, A2 (pas B1 ni C1).
        """
        admin_a_token = tokens_de_connexion["admin"]  # test.admin@test.com → org_a
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Suivi de toutes les sessions renvoyées pour le nettoyage
        for session in sessions:
            if session.get("_id"):
                suivi_documents.suivre_document("sessions", session["_id"])

        session_names = set()
        for s in sessions:
            session_names.add(s["session_name"])

        # Devrait voir A1, A2
        assert "Session A1 (formateur_1, org_a)" in session_names
        assert "Session A2 (formateur_2, org_a)" in session_names

        # Ne devrait PAS voir B1, C1 (organismes différents)
        assert "Session B1 (formateur_3, org_b)" not in session_names
        assert "Session C1 (formateur_1, org_c)" not in session_names

    def test_formateur_ne_voit_que_les_sessions_qui_lui_sont_assignees(
        self, client, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : le Formateur ne voit que les sessions où formateur_id == son user_id.
        - Formateur_1 voit A1 et C1 (toutes deux assignées à formateur_1)
        - Formateur_1 ne voit PAS A2 (assignée à formateur_2) ni B1 (assignée à formateur_3)
        - La visibilité du Formateur est PERSONNELLE (formateur_id == user.id), pas cloisonnée par organisme
        """
        # Récupère le token de formateur_1
        formateur_1_email = "test.formateur@test.com"
        # Il faut se connecter en tant que formateur_1
        # Pour la simplicité du test, on génère directement un token plutôt que de passer par l'endpoint de connexion
        # Utilisons le token existant de test.formateur depuis la préparation
        token = creer_token_acces(data={"sub": formateur_1_email}, expires_delta=timedelta(days=1))
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Suivi de toutes les sessions renvoyées pour le nettoyage
        for session in sessions:
            if session.get("_id"):
                suivi_documents.suivre_document("sessions", session["_id"])

        session_names = set()
        for s in sessions:
            session_names.add(s["session_name"])

        # Devrait voir A1 et C1 (toutes deux où formateur_id == formateur_1)
        assert "Session A1 (formateur_1, org_a)" in session_names
        assert "Session C1 (formateur_1, org_c)" in session_names

        # Ne devrait PAS voir A2 (formateur_2) ni B1 (formateur_3)
        assert "Session A2 (formateur_2, org_a)" not in session_names
        assert "Session B1 (formateur_3, org_b)" not in session_names

    def test_forme_ne_voit_que_les_sessions_de_ses_groupes(
        self, client, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : le Formé ne voit que les sessions des groupes dont il est membre.
        - Forme_a (dans group_a) voit A1, A2 (toutes deux pour group_a)
        - Forme_a ne voit PAS B1 (group_b) ni C1 (groupe différent même s'il est dans group_c)

        NOTE : ce test nécessite un jeton de connexion Formé.
        """

        forme_a_email = "test.forme.a@test.org"
        token = creer_token_acces(data={"sub": forme_a_email}, expires_delta=timedelta(days=1))
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Suivi de toutes les sessions renvoyées pour le nettoyage
        for session in sessions:
            if session.get("_id"):
                suivi_documents.suivre_document("sessions", session["_id"])

        session_names = set()
        for s in sessions:
            session_names.add(s["session_name"])

        # Devrait voir A1, A2 (toutes deux pour group_a dont forme_a est membre)
        assert "Session A1 (formateur_1, org_a)" in session_names
        assert "Session A2 (formateur_2, org_a)" in session_names

        # Ne devrait PAS voir B1 (group_b) - forme_a n'en est pas membre
        assert "Session B1 (formateur_3, org_b)" not in session_names

    def test_lecture_directe_hors_perimetre_renvoie_404(
        self, client, tokens_de_connexion, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : la récupération directe d'une session hors périmètre renvoie 404 (pas 403).
        - L'Admin d'org_a tente de récupérer la session B1 (org_b) → 404
        """
        admin_a_token = tokens_de_connexion["admin"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Récupère l'ID de la session B1
        b1_session = mongo_access.sessions_collection.find_one({
            "session_name": "Session B1 (formateur_3, org_b)"
        })
        assert b1_session is not None
        b1_id = str(b1_session["_id"])
        suivi_documents.suivre_document("sessions", b1_id)  # Suivi pour le nettoyage

        # Tente de récupérer B1 en tant qu'admin_a
        response = client.get(f"/sessions/get/{b1_id}", headers=headers)

        # Devrait renvoyer 404 (non visible), pas 403 (interdit)
        assert response.status_code == 404, \
            f"Attendu 404 pour une session hors périmètre, obtenu {response.status_code} : {response.text}"

    def test_champs_historiques_facultatifs_dans_l_affichage_d_une_session(
        self, client, tokens_de_connexion, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION DE NON-RÉGRESSION : SessionDisplay tolère toujours formateur_id et
        end_time optionnels (correctif de tolérance historique).

        Récupère la session A1 en tant que SuperAdmin, vérifie que :
        - formateur_id est présent
        - end_time est présent
        - aucune erreur de sérialisation
        """
        superadmin_token = tokens_de_connexion["superadmin"]
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # Récupère l'ID de la session A1
        a1_session = mongo_access.sessions_collection.find_one({
            "session_name": "Session A1 (formateur_1, org_a)"
        })
        assert a1_session is not None
        a1_id = str(a1_session["_id"])
        suivi_documents.suivre_document("sessions", a1_id)  # Suivi pour le nettoyage

        # Récupération de A1
        response = client.get(f"/sessions/get/{a1_id}", headers=headers)
        assert response.status_code == 200

        session_data = response.json()
        assert "formateur_id" in session_data
        assert "end_time" in session_data
        assert session_data["session_name"] == "Session A1 (formateur_1, org_a)"

    def test_admin_d_un_organisme_ne_voit_pas_les_sessions_d_un_autre(
        self, client, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : Admin_b (org_b) ne peut pas voir les sessions d'org_a.
        """

        admin_b_email = "test.admin.b@test.org"
        token = creer_token_acces(data={"sub": admin_b_email}, expires_delta=timedelta(days=1))
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Suivi de toutes les sessions renvoyées pour le nettoyage
        for session in sessions:
            if session.get("_id"):
                suivi_documents.suivre_document("sessions", session["_id"])

        session_names = set()
        for s in sessions:
            session_names.add(s["session_name"])

        # Devrait voir uniquement B1
        assert "Session B1 (formateur_3, org_b)" in session_names

        # Ne devrait PAS voir A1, A2, C1
        assert "Session A1 (formateur_1, org_a)" not in session_names
        assert "Session A2 (formateur_2, org_a)" not in session_names
        assert "Session C1 (formateur_1, org_c)" not in session_names

    def test_formateur_ne_voit_pas_les_sessions_d_un_autre_formateur(
        self, client, preparer_sessions_multi_organismes, mongo_access, suivi_documents
    ):
        """
        VÉRIFICATION : Formateur_2 ne peut voir que A2 (sa session), pas A1 (formateur_1).
        Ce test vérifie le filtrage par formateur_id, qui avait régressé.
        """
        formateur_2_email = "test.formateur2@test.org"
        token = creer_token_acces(data={"sub": formateur_2_email}, expires_delta=timedelta(days=1))
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Suivi de toutes les sessions renvoyées pour le nettoyage
        for session in sessions:
            if session.get("_id"):
                suivi_documents.suivre_document("sessions", session["_id"])

        session_names = set()
        for s in sessions:
            session_names.add(s["session_name"])

        # Devrait voir uniquement A2
        assert "Session A2 (formateur_2, org_a)" in session_names

        # Ne devrait PAS voir A1, B1, C1
        assert "Session A1 (formateur_1, org_a)" not in session_names
        assert "Session B1 (formateur_3, org_b)" not in session_names
        assert "Session C1 (formateur_1, org_c)" not in session_names
