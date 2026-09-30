"""
Tests RBAC de contrôle d'accès aux requêtes
=============================================

Tests de l'application du cloisonnement par propriétaire/organisme sur l'endpoint
GET /prompts/get/{id} via check_resource_access() :
- Le SuperAdmin contourne le contrôle d'accès (accède à n'importe quelle requête)
- Le propriétaire accède à sa propre requête (200)
- L'Admin accède à la requête d'un utilisateur du même organisme (200)
- L'Admin accède à la requête d'un utilisateur d'un organisme différent (403)
- Le Formateur/Formé (ni propriétaire, ni Admin) accède à la requête d'un autre utilisateur (403)

Schéma : reprend la structure de test_video_access_control.py avec une
         configuration multi-organismes, mais teste l'accès individuel à une
         ressource via check_resource_access() dans ServiceBase.
"""
from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_ORG_TEST


@pytest.fixture
def setup_multi_org_prompts(mongo_access, doc_tracker):
    """
    Crée des données de test multi-organismes pour vérifier le contrôle d'accès aux requêtes.

    Structure :
    - ORG_A (ID_ORG_TEST) :
      - admin_a : Admin dans ORG_A
      - formateur_a : Formateur dans ORG_A
      - formé_a : Formé dans ORG_A
      - Requêtes : 3 requêtes appartenant à différents utilisateurs d'ORG_A

    - ORG_B (nouvel organisme) :
      - admin_b : Admin dans ORG_B
      - formateur_b : Formateur dans ORG_B
      - formé_b : Formé dans ORG_B
      - Requêtes : 2 requêtes appartenant à différents utilisateurs d'ORG_B

    - SuperAdmin : sans organisme (organism_id=None)

    Ce test vérifie que :
    - Admin_A ne peut pas accéder aux requêtes d'ORG_B
    - Admin_A peut accéder aux requêtes d'autres utilisateurs d'ORG_A
    - Le SuperAdmin peut accéder à toutes les requêtes des deux organismes
    - Formateur_A ne peut pas accéder aux requêtes d'autres utilisateurs
    - Le propriétaire peut toujours accéder à sa propre requête
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "prompts": [],
    }

    try:
        # 1. Création du second organisme (ORG_B)
        org_b_id = ObjectId()
        mongo.organismes_collection.insert_one({
            "_id": org_b_id,
            "nom": "Test Organization B",
            "adresse": "2 Test Street B",
            "ville": "Test City B",
            "code_postal": "00001",
            "contact": "testb@test.org",
            "org_code": "TESTORG_B",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("organismes", org_b_id)
        created_docs["orgs"].append(org_b_id)

        # 2. Création des utilisateurs pour ORG_A
        admin_a_id = ObjectId()
        admin_a_email = "test.admin.a.prompt@test.org"
        mongo.users_collection.insert_one({
            "_id": admin_a_id,
            "email": admin_a_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "AdminA",
            "roles": ["Admin"],
            "organism_id": ID_ORG_TEST,
            "matricule": "PROMPT-ADMIN-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_a_id)
        created_docs["users"].append({"email": admin_a_email, "id": admin_a_id})

        formateur_a_id = ObjectId()
        formateur_a_email = "test.formateur.a.prompt@test.org"
        mongo.users_collection.insert_one({
            "_id": formateur_a_id,
            "email": formateur_a_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FmtA",
            "roles": ["Formateur"],
            "organism_id": ID_ORG_TEST,
            "matricule": "PROMPT-FORM-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_a_id)
        created_docs["users"].append({"email": formateur_a_email, "id": formateur_a_id})

        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a.prompt@test.org"
        mongo.users_collection.insert_one({
            "_id": forme_a_id,
            "email": forme_a_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FormeA",
            "roles": ["Formé"],
            "organism_id": ID_ORG_TEST,
            "matricule": "PROMPT-STUD-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # 3. Création des utilisateurs pour ORG_B
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b.prompt@test.org"
        mongo.users_collection.insert_one({
            "_id": admin_b_id,
            "email": admin_b_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "AdminB",
            "roles": ["Admin"],
            "organism_id": org_b_id,
            "matricule": "PROMPT-ADMIN-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        formateur_b_id = ObjectId()
        formateur_b_email = "test.formateur.b.prompt@test.org"
        mongo.users_collection.insert_one({
            "_id": formateur_b_id,
            "email": formateur_b_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FmtB",
            "roles": ["Formateur"],
            "organism_id": org_b_id,
            "matricule": "PROMPT-FORM-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_b_id)
        created_docs["users"].append({"email": formateur_b_email, "id": formateur_b_id})

        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b.prompt@test.org"
        mongo.users_collection.insert_one({
            "_id": forme_b_id,
            "email": forme_b_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FormeB",
            "roles": ["Formé"],
            "organism_id": org_b_id,
            "matricule": "PROMPT-STUD-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 4. Création des requêtes pour ORG_A (3 requêtes de 3 utilisateurs différents)
        # Requête A1 : appartenant à Admin_A
        prompt_a1 = {
            "_id": ObjectId(),
            "user_email": admin_a_email,
            "user_prompt": "Explain quantum computing",
            "generated_response": "Quantum computing uses quantum bits...",
            "modelused": "gpt-4",
            "page": "ai-tools",
            "type": "text",
            "image_name": None,
            "cost": 0.05,
            "tokens_in": 20,
            "tokens_out": 150,
            "total_tokens": 170,
            "created_at": datetime.now(timezone.utc)
        }

        # Requête A2 : appartenant à Formateur_A
        prompt_a2 = {
            "_id": ObjectId(),
            "user_email": formateur_a_email,
            "user_prompt": "What is machine learning?",
            "generated_response": "Machine learning is a subset of AI...",
            "modelused": "gpt-4",
            "page": "ai-tools",
            "type": "text",
            "image_name": None,
            "cost": 0.05,
            "tokens_in": 18,
            "tokens_out": 140,
            "total_tokens": 158,
            "created_at": datetime.now(timezone.utc)
        }

        # Requête A3 : appartenant à Formé_A
        prompt_a3 = {
            "_id": ObjectId(),
            "user_email": forme_a_email,
            "user_prompt": "Explain neural networks",
            "generated_response": "Neural networks are inspired by the brain...",
            "modelused": "gpt-4",
            "page": "ai-tools",
            "type": "text",
            "image_name": None,
            "cost": 0.05,
            "tokens_in": 16,
            "tokens_out": 130,
            "total_tokens": 146,
            "created_at": datetime.now(timezone.utc)
        }

        mongo.prompt_collection.insert_many([prompt_a1, prompt_a2, prompt_a3])
        doc_tracker.track("prompt", prompt_a1["_id"])
        doc_tracker.track("prompt", prompt_a2["_id"])
        doc_tracker.track("prompt", prompt_a3["_id"])
        created_docs["prompts"].extend([prompt_a1, prompt_a2, prompt_a3])

        # 5. Création des requêtes pour ORG_B (2 requêtes de 2 utilisateurs différents)
        # Requête B1 : appartenant à Admin_B
        prompt_b1 = {
            "_id": ObjectId(),
            "user_email": admin_b_email,
            "user_prompt": "How does blockchain work?",
            "generated_response": "Blockchain is a distributed ledger...",
            "modelused": "gpt-4",
            "page": "tech-concepts",
            "type": "text",
            "image_name": None,
            "cost": 0.06,
            "tokens_in": 22,
            "tokens_out": 160,
            "total_tokens": 182,
            "created_at": datetime.now(timezone.utc)
        }

        # Requête B2 : appartenant à Formateur_B
        prompt_b2 = {
            "_id": ObjectId(),
            "user_email": formateur_b_email,
            "user_prompt": "Explain cloud computing",
            "generated_response": "Cloud computing provides on-demand computing...",
            "modelused": "gpt-4",
            "page": "tech-concepts",
            "type": "text",
            "image_name": None,
            "cost": 0.06,
            "tokens_in": 21,
            "tokens_out": 155,
            "total_tokens": 176,
            "created_at": datetime.now(timezone.utc)
        }

        mongo.prompt_collection.insert_many([prompt_b1, prompt_b2])
        doc_tracker.track("prompt", prompt_b1["_id"])
        doc_tracker.track("prompt", prompt_b2["_id"])
        created_docs["prompts"].extend([prompt_b1, prompt_b2])

        yield {
            "orgs": {
                "org_a": str(ID_ORG_TEST),
                "org_b": str(org_b_id),
            },
            "users": {
                "admin_a": {"id": str(admin_a_id), "email": admin_a_email},
                "formateur_a": {"id": str(formateur_a_id), "email": formateur_a_email},
                "forme_a": {"id": str(forme_a_id), "email": forme_a_email},
                "admin_b": {"id": str(admin_b_id), "email": admin_b_email},
                "formateur_b": {"id": str(formateur_b_id), "email": formateur_b_email},
                "forme_b": {"id": str(forme_b_id), "email": forme_b_email},
            },
            "prompts": {
                "a1": {"id": str(prompt_a1["_id"]), "owner": admin_a_email},
                "a2": {"id": str(prompt_a2["_id"]), "owner": formateur_a_email},
                "a3": {"id": str(prompt_a3["_id"]), "owner": forme_a_email},
                "b1": {"id": str(prompt_b1["_id"]), "owner": admin_b_email},
                "b2": {"id": str(prompt_b2["_id"]), "owner": formateur_b_email},
            }
        }

    except Exception:

        raise


@pytest.mark.prompts
class TestPromptAccessControl:
    """
    Tests complets du contrôle d'accès aux requêtes via check_resource_access().
    Vérifie le comportement SuperAdmin/Admin/Formateur/Formé sur GET /prompts/get/{id}.
    """

    def test_owner_accesses_own_prompt_200(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 1 : le propriétaire accède à sa propre requête → 200 OK.

        Attendu : Admin_A appelle GET /prompts/get/{prompt_a1_id} (sa propre requête)
                  Doit renvoyer 200 et la requête
        """
        admin_a_email = setup_multi_org_prompts["users"]["admin_a"]["email"]
        prompt_a1_id = setup_multi_org_prompts["prompts"]["a1"]["id"]

        # Connexion en tant qu'admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A appelle GET /prompts/get/{prompt_a1_id} (sa propre requête)
        response = client.get(f"/prompts/get/{prompt_a1_id}", headers=headers)
        assert response.status_code == 200, f"GET /prompts/get/{prompt_a1_id} a échoué : {response.text}"

        prompt = response.json()
        assert prompt["id"] == prompt_a1_id, f"Requête {prompt_a1_id} attendue, obtenu {prompt['id']}"
        assert prompt["user_email"] == admin_a_email, f"Propriétaire {admin_a_email} attendu, obtenu {prompt['user_email']}"

        print(f"[OK] Le propriétaire (Admin_A) accède à sa propre requête {prompt_a1_id} → 200")

    def test_admin_accesses_prompt_from_same_org_200(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 2 : l'Admin accède à la requête d'un utilisateur du MÊME organisme → 200 OK.

        Attendu : Admin_A appelle GET /prompts/get/{prompt_a2_id} (appartenant à Formateur_A, même organisme)
                  Doit renvoyer 200 et la requête
        """
        admin_a_email = setup_multi_org_prompts["users"]["admin_a"]["email"]
        formateur_a_email = setup_multi_org_prompts["users"]["formateur_a"]["email"]
        prompt_a2_id = setup_multi_org_prompts["prompts"]["a2"]["id"]

        # Connexion en tant qu'admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A appelle GET /prompts/get/{prompt_a2_id} (appartenant à Formateur_A, même organisme)
        response = client.get(f"/prompts/get/{prompt_a2_id}", headers=headers)
        assert response.status_code == 200, (
            f"L'Admin devrait pouvoir accéder à une requête du même organisme, obtenu {response.status_code} : {response.text}"
        )

        prompt = response.json()
        assert prompt["id"] == prompt_a2_id, f"Requête {prompt_a2_id} attendue, obtenu {prompt['id']}"
        assert prompt["user_email"] == formateur_a_email, (
            f"Propriétaire {formateur_a_email} attendu, obtenu {prompt['user_email']}"
        )

        print("[OK] L'Admin (Admin_A) accède à la requête d'un utilisateur du même organisme (Formateur_A) → 200")

    def test_admin_accesses_prompt_from_different_org_403(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 3 : l'Admin accède à la requête d'un utilisateur d'un organisme DIFFÉRENT → 403 Forbidden.

        Attendu : Admin_A appelle GET /prompts/get/{prompt_b1_id} (appartenant à Admin_B, organisme différent)
                  Doit renvoyer 403 Forbidden
        """
        admin_a_email = setup_multi_org_prompts["users"]["admin_a"]["email"]
        prompt_b1_id = setup_multi_org_prompts["prompts"]["b1"]["id"]

        # Connexion en tant qu'admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A tente d'accéder à prompt_b1 (d'un organisme différent)
        response = client.get(f"/prompts/get/{prompt_b1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Admin_A devrait recevoir un 403 pour une requête d'un autre organisme, obtenu {response.status_code} : {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "non autorisé" in error_detail.lower(), (
            f"'non autorisé' attendu dans le message d'erreur, obtenu : {error_detail}"
        )

        print("[OK] L'Admin (Admin_A) tente d'accéder à la requête d'un utilisateur d'un autre organisme → 403")

    def test_formateur_accesses_other_user_prompt_403(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 4 : le Formateur/Formé (ni propriétaire, ni Admin) accède à la requête d'un autre utilisateur → 403 Forbidden.

        Attendu : Formateur_A appelle GET /prompts/get/{prompt_a1_id} (appartenant à Admin_A, même organisme mais pas propriétaire)
                  Doit renvoyer 403 Forbidden
        """
        formateur_a_email = setup_multi_org_prompts["users"]["formateur_a"]["email"]
        prompt_a1_id = setup_multi_org_prompts["prompts"]["a1"]["id"]

        # Connexion en tant que formateur_a
        response = client.post(
            "/auth/token",
            data={"username": formateur_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        formateur_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {formateur_a_token}"}

        # Formateur_A tente d'accéder à prompt_a1 (appartenant à Admin_A, même organisme mais pas propriétaire)
        response = client.get(f"/prompts/get/{prompt_a1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Le Formateur devrait recevoir un 403 pour une requête dont il n'est pas propriétaire, obtenu {response.status_code} : {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "non autorisé" in error_detail.lower(), (
            f"'non autorisé' attendu dans le message d'erreur, obtenu : {error_detail}"
        )

        print("[OK] Le Formateur (Formateur_A) tente d'accéder à la requête d'un autre utilisateur → 403")

    def test_superadmin_accesses_any_prompt_200(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        BONUS : le SuperAdmin contourne le contrôle d'accès et accède à n'importe quelle requête → 200 OK.

        Attendu : le SuperAdmin appelle GET /prompts/get/{prompt_b1_id} (d'un organisme différent)
                  Doit renvoyer 200 et la requête (contrôle d'accès contourné)
        """
        superadmin_token = login_tokens.get("superadmin")
        assert superadmin_token, "Jeton superadmin introuvable dans login_tokens"
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # Le SuperAdmin accède à prompt_b1 (d'org_b)
        prompt_b1_id = setup_multi_org_prompts["prompts"]["b1"]["id"]
        response = client.get(f"/prompts/get/{prompt_b1_id}", headers=headers)
        assert response.status_code == 200, (
            f"Le SuperAdmin devrait pouvoir accéder à n'importe quelle requête, obtenu {response.status_code} : {response.text}"
        )

        prompt = response.json()
        assert prompt["id"] == prompt_b1_id, f"Requête {prompt_b1_id} attendue, obtenu {prompt['id']}"

        print("[OK] Le SuperAdmin accède à la requête d'un organisme différent → 200 (contournement)")
