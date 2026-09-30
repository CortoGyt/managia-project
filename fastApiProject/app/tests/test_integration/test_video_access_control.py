"""
Tests RBAC de contrôle d'accès aux vidéos
============================================

Tests de l'application du cloisonnement par propriétaire/organisme sur
l'endpoint GET /videos/ :
- Le SuperAdmin voit toutes les vidéos, tous organismes confondus
- L'Admin ne voit que les vidéos de son organisme
- Le Formateur/Formé ne voit que ses propres vidéos (le paramètre est ignoré)

Schéma : reprend la structure de test_session_visibility_scoping.py avec une
         configuration multi-organismes.
"""
from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_ORG_TEST


@pytest.fixture
def setup_multi_org_videos(mongo_access, doc_tracker):
    """
    Crée des données de test multi-organismes pour vérifier le contrôle d'accès aux vidéos.

    Structure :
    - ORG_A (ID_ORG_TEST) :
      - admin_a : utilisateur dans ORG_A
      - formateur_a : utilisateur dans ORG_A
      - formé_a : utilisateur dans ORG_A
      - Vidéos : 3 vidéos appartenant à différents utilisateurs d'ORG_A

    - ORG_B (nouvel organisme) :
      - admin_b : utilisateur dans ORG_B
      - formateur_b : utilisateur dans ORG_B
      - formé_b : utilisateur dans ORG_B
      - Vidéos : 2 vidéos appartenant à différents utilisateurs d'ORG_B

    - SuperAdmin : sans organisme (organism_id=None)

    Ce test vérifie que :
    - Admin_A ne peut pas voir les vidéos d'ORG_B
    - Le SuperAdmin voit toutes les vidéos des deux organismes
    - Formateur_A ignore le paramètre user_email
    - Formé_A ignore le paramètre user_email
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "videos": [],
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

        # 2. Création des utilisateurs pour ORG_A (réutilise les fixtures admin/formateur existantes ou en crée de nouvelles)
        admin_a_id = ObjectId()
        admin_a_email = "test.admin.a@test.org"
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
            "matricule": "VIDEO-ADMIN-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_a_id)
        created_docs["users"].append({"email": admin_a_email, "id": admin_a_id})

        formateur_a_id = ObjectId()
        formateur_a_email = "test.formateur.a.video@test.org"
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
            "matricule": "VIDEO-FORM-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_a_id)
        created_docs["users"].append({"email": formateur_a_email, "id": formateur_a_id})

        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a.video@test.org"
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
            "matricule": "VIDEO-STUD-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # 3. Création des utilisateurs pour ORG_B
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b.video@test.org"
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
            "matricule": "VIDEO-ADMIN-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        formateur_b_id = ObjectId()
        formateur_b_email = "test.formateur.b.video@test.org"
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
            "matricule": "VIDEO-FORM-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_b_id)
        created_docs["users"].append({"email": formateur_b_email, "id": formateur_b_id})

        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b.video@test.org"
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
            "matricule": "VIDEO-STUD-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 4. Création des vidéos pour ORG_A (3 vidéos de 3 utilisateurs différents)
        video_a1 = {
            "_id": ObjectId(),
            "user_email": admin_a_email,
            "prompt": "Video A1 owned by Admin A",
            "video_url": "https://example.com/a1.mp4",
            "public_id": "a1_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        video_a2 = {
            "_id": ObjectId(),
            "user_email": formateur_a_email,
            "prompt": "Video A2 owned by Formateur A",
            "video_url": "https://example.com/a2.mp4",
            "public_id": "a2_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        video_a3 = {
            "_id": ObjectId(),
            "user_email": forme_a_email,
            "prompt": "Video A3 owned by Formé A",
            "video_url": "https://example.com/a3.mp4",
            "public_id": "a3_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.video_collection.insert_many([video_a1, video_a2, video_a3])
        doc_tracker.track("video", video_a1["_id"])
        doc_tracker.track("video", video_a2["_id"])
        doc_tracker.track("video", video_a3["_id"])
        created_docs["videos"].extend([video_a1, video_a2, video_a3])

        # 5. Création des vidéos pour ORG_B (2 vidéos de 2 utilisateurs différents)
        video_b1 = {
            "_id": ObjectId(),
            "user_email": admin_b_email,
            "prompt": "Video B1 owned by Admin B",
            "video_url": "https://example.com/b1.mp4",
            "public_id": "b1_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        video_b2 = {
            "_id": ObjectId(),
            "user_email": formateur_b_email,
            "prompt": "Video B2 owned by Formateur B",
            "video_url": "https://example.com/b2.mp4",
            "public_id": "b2_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.video_collection.insert_many([video_b1, video_b2])
        doc_tracker.track("video", video_b1["_id"])
        doc_tracker.track("video", video_b2["_id"])
        created_docs["videos"].extend([video_b1, video_b2])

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
            "videos": {
                "a1": {"id": str(video_a1["_id"]), "owner": admin_a_email},
                "a2": {"id": str(video_a2["_id"]), "owner": formateur_a_email},
                "a3": {"id": str(video_a3["_id"]), "owner": forme_a_email},
                "b1": {"id": str(video_b1["_id"]), "owner": admin_b_email},
                "b2": {"id": str(video_b2["_id"]), "owner": formateur_b_email},
            }
        }

    except Exception:

        raise


@pytest.mark.videos
class TestVideoAccessControl:
    """
    Tests complets du contrôle d'accès aux vidéos (propriétaire/cloisonnement).
    Vérifie le comportement SuperAdmin/Admin/Formateur/Formé sur GET /videos/.
    """

    def test_admin_without_user_email_sees_own_org_videos(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 1 : l'Admin SANS user_email → voit les vidéos de TOUS les utilisateurs de son organisme.

        Attendu : Admin_A appelle GET /videos/ (sans paramètre user_email)
                  Doit renvoyer 3 vidéos (a1, a2, a3) d'ORG_A
                  Ne doit PAS renvoyer les vidéos d'ORG_B
        """
        # Nécessite une connexion en tant qu'admin_a (création manuelle du jeton, absent des fixtures standards)
        admin_a_email = setup_multi_org_videos["users"]["admin_a"]["email"]
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A appelle GET /videos/ sans paramètre user_email
        response = client.get("/videos/", headers=headers)
        assert response.status_code == 200, f"GET /videos/ a échoué : {response.text}"

        videos = response.json()
        assert isinstance(videos, list), f"Liste attendue, obtenu {type(videos)}"

        # Extraction des emails des propriétaires des vidéos renvoyées
        owner_emails = set()
        for v in videos:
            owner_emails.add(v.get("user_email"))

        # VÉRIFICATION : devrait voir les vidéos de tous les utilisateurs d'ORG_A (admin_a, formateur_a, forme_a)
        org_a_users = {
            setup_multi_org_videos["users"]["admin_a"]["email"],
            setup_multi_org_videos["users"]["formateur_a"]["email"],
            setup_multi_org_videos["users"]["forme_a"]["email"],
        }
        org_b_users = {
            setup_multi_org_videos["users"]["admin_b"]["email"],
            setup_multi_org_videos["users"]["formateur_b"]["email"],
        }

        # Toutes les vidéos d'ORG_A devraient être présentes
        for org_a_email in org_a_users:
            assert org_a_email in owner_emails, (
                f"Admin_A devrait voir la vidéo de {org_a_email} (même organisme), "
                f"mais obtenu owner_emails={owner_emails}"
            )

        # Aucune vidéo d'ORG_B ne devrait être présente
        for org_b_email in org_b_users:
            assert org_b_email not in owner_emails, (
                f"Admin_A ne devrait PAS voir la vidéo de {org_b_email} (organisme différent), "
                f"mais elle est dans owner_emails={owner_emails}"
            )

        print(f"[OK] L'Admin sans user_email voit {len(videos)} vidéos (toutes de son organisme)")

    def test_admin_with_other_org_user_email_gets_403(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 2 : l'Admin AVEC user_email d'un utilisateur d'un AUTRE organisme → 403.

        Attendu : Admin_A appelle GET /videos?user_email=admin_b@org_b (organisme différent)
                  Doit renvoyer 403 Forbidden
        """
        admin_a_email = setup_multi_org_videos["users"]["admin_a"]["email"]
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A tente d'accéder aux vidéos d'admin_b (organisme différent)
        admin_b_email = setup_multi_org_videos["users"]["admin_b"]["email"]
        response = client.get(f"/videos/?user_email={admin_b_email}", headers=headers)

        # Devrait être 403 Forbidden
        assert response.status_code == 403, (
            f"Attendu 403, obtenu {response.status_code} : {response.text}"
        )
        error_detail = response.json().get("detail", "")
        assert "Non autorisé" in error_detail or "non autorisé" in error_detail.lower(), (
            f"'Non autorisé' attendu dans le message d'erreur, obtenu : {error_detail}"
        )

        print("[OK] Admin_A reçoit un 403 en tentant d'accéder aux vidéos d'un utilisateur d'un autre organisme")

    def test_superadmin_without_user_email_sees_all_videos(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 3 : le SuperAdmin SANS user_email → voit les vidéos de TOUS les organismes.

        Attendu : le SuperAdmin appelle GET /videos/ (sans paramètre user_email)
                  Doit renvoyer 5 vidéos au total (3 d'ORG_A + 2 d'ORG_B)
        """
        superadmin_token = login_tokens.get("superadmin")
        assert superadmin_token, "Jeton superadmin introuvable dans login_tokens"
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # Le SuperAdmin appelle GET /videos/ sans paramètre user_email
        response = client.get("/videos/", headers=headers)
        assert response.status_code == 200, f"GET /videos/ a échoué : {response.text}"

        videos = response.json()
        assert isinstance(videos, list), f"Liste attendue, obtenu {type(videos)}"

        # VÉRIFICATION : devrait voir les 5 vidéos (des deux organismes)
        owner_emails = set()
        for v in videos:
            owner_emails.add(v.get("user_email"))

        all_expected_emails = {
            setup_multi_org_videos["users"]["admin_a"]["email"],
            setup_multi_org_videos["users"]["formateur_a"]["email"],
            setup_multi_org_videos["users"]["forme_a"]["email"],
            setup_multi_org_videos["users"]["admin_b"]["email"],
            setup_multi_org_videos["users"]["formateur_b"]["email"],
        }

        # Filtre pour ne garder que nos vidéos de test
        test_videos = []
        for v in videos:
            if v.get("user_email") in all_expected_emails:
                test_videos.append(v)
        assert len(test_videos) == 5, (
            f"Le SuperAdmin devrait voir les 5 vidéos de test, mais {len(test_videos)} obtenues : "
            f"owner_emails={owner_emails}"
        )

        print(f"[OK] Le SuperAdmin voit les {len(test_videos)} vidéos de tous les organismes")

    def test_formateur_ignores_user_email_parameter(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCÉNARIO 4 : le Formateur/Formé AVEC user_email → le paramètre est ignoré,
                   seules ses propres vidéos sont renvoyées.

        Attendu : Formateur_A appelle GET /videos?user_email=admin_a@... (tente de récupérer les vidéos de l'admin)
                  Doit renvoyer uniquement sa propre vidéo (a2), PAS celle d'admin_a (a1)
                  Aucune erreur, juste un cloisonnement forcé sur son propre email
        """
        formateur_a_email = setup_multi_org_videos["users"]["formateur_a"]["email"]
        response = client.post(
            "/auth/token",
            data={"username": formateur_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200
        formateur_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {formateur_a_token}"}

        # Formateur_A tente de passer user_email=admin_a, qui devrait être ignoré
        admin_a_email = setup_multi_org_videos["users"]["admin_a"]["email"]
        response = client.get(f"/videos/?user_email={admin_a_email}", headers=headers)

        assert response.status_code == 200, (
            f"Le Formateur devrait obtenir 200 (paramètre ignoré), obtenu {response.status_code} : {response.text}"
        )

        videos = response.json()
        assert isinstance(videos, list), f"Liste attendue, obtenu {type(videos)}"

        # VÉRIFICATION : devrait voir UNIQUEMENT sa propre vidéo (a2), PAS celle d'admin_a (a1)
        returned_emails = set()
        for v in videos:
            returned_emails.add(v.get("user_email"))

        # Filtre pour ne garder que nos vidéos de test
        test_video_emails = {
            setup_multi_org_videos["users"]["admin_a"]["email"],
            setup_multi_org_videos["users"]["formateur_a"]["email"],
            setup_multi_org_videos["users"]["forme_a"]["email"],
        }

        all_test_videos_are_own = True
        for v in videos:
            if v.get("user_email") in test_video_emails and v.get("user_email") != formateur_a_email:
                all_test_videos_are_own = False
                break

        assert admin_a_email not in returned_emails or len(videos) == 0 or all_test_videos_are_own, (
            f"Formateur_A ne devrait PAS voir les vidéos d'admin_a même en les demandant. "
            f"Emails renvoyés : {returned_emails}"
        )

        # Vérifie que ses propres vidéos sont présentes
        own_videos = []
        for v in videos:
            if v.get("user_email") == formateur_a_email:
                own_videos.append(v)
        assert len(own_videos) > 0, (
            f"Formateur_A devrait voir au moins 1 de ses propres vidéos, "
            f"mais vidéos obtenues de : {returned_emails}"
        )

        print(f"[OK] Formateur_A ne voit que ses propres vidéos ({len(own_videos)}), le paramètre user_email est ignoré")
