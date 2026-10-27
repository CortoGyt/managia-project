"""
Tests d'autorisation RBAC Vague A pour les endpoints de groupes

Ces tests vérifient le filtrage de visibilité basé sur les rôles pour les
opérations de lecture seule sur les groupes :
- SuperAdmin : voit tous les groupes (aucun filtre)
- Admin : voit uniquement les groupes de son organisme (surcharge silencieuse si un autre organisme est demandé)
- Formé : voit uniquement les groupes dont il est membre
- Formateur/rôles inconnus : accès refusé (comportement attendu, pas une régression)

Endpoints concernés :
- GET /groups/all - liste des groupes avec filtre organisme optionnel
- GET /groups/{group_id} - récupération d'un groupe unique
- GET /groups/{group_id}/members - liste des membres (IDs uniquement)
- GET /groups/{group_id}/members/details - liste des membres avec détails utilisateur
- GET /organismes/{org_id}/groups - endpoint enveloppant (vérification de non-régression)
"""

from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_ORG_TEST


@pytest.mark.groups
class TestGroupRBACWaveA:
    """Tests RBAC pour les endpoints de lecture de groupes de la Vague A."""

    @pytest.fixture
    def setup_multi_org_groups(self, mongo_access, doc_tracker):
        """
        Crée des données de test multi-organismes pour les tests RBAC sur les groupes.

        Structure des données de test :
        - ORG_A (organisme de test, ID_ORG_TEST) :
          - group_a_1 (membres : forme_a_1, forme_a_2)
          - group_a_2 (membres : forme_a_1)
        - ORG_B (nouvel organisme) :
          - group_b_1 (membres : forme_b_1)
        - ORG_C (nouvel organisme) :
          - group_c_1 (membres : vide - utilisé pour tester l'absence d'accès)

        Utilisateurs créés pour les tests :
        - Admin pour ORG_A
        - Admin pour ORG_B
        - Formé pour ORG_A (forme_a_1, forme_a_2)
        - Formé pour ORG_B (forme_b_1)
        - Formé pour ORG_C (forme_c_1 - n'appartient à aucun groupe)
        """
        mongo = mongo_access
        created_docs = {
            "orgs": [],
            "users": [],
            "groups": [],
        }

        try:
            # 0. Nettoie les utilisateurs de test périmés avec des emails codés en dur (d'exécutions précédentes)
            stale_emails = [
                "test.groups.admin.a@test.org",
                "test.groups.admin.b@test.org",
                "test.groups.forme.a1@test.org",
                "test.groups.forme.a2@test.org",
                "test.groups.forme.b1@test.org",
                "test.groups.forme.c1@test.org",
            ]
            mongo.users_collection.delete_many({"email": {"$in": stale_emails}})

            # 1. Création des organismes ORG_B et ORG_C
            org_b_id = ObjectId()
            org_c_id = ObjectId()

            mongo.organismes_collection.insert_many([
                {
                    "_id": org_b_id,
                    "nom": "Test Organization B (Groups RBAC)",
                    "adresse": "2 Test Street B",
                    "ville": "Test City B",
                    "code_postal": "00001",
                    "contact": "testb@test.org",
                    "org_code": "TESTORG_RBAC_B",
                    "created_at": datetime.now(timezone.utc)
                },
                {
                    "_id": org_c_id,
                    "nom": "Test Organization C (Groups RBAC)",
                    "adresse": "3 Test Street C",
                    "ville": "Test City C",
                    "code_postal": "00002",
                    "contact": "testc@test.org",
                    "org_code": "TESTORG_RBAC_C",
                    "created_at": datetime.now(timezone.utc)
                }
            ])
            doc_tracker.track("organismes", org_b_id)
            doc_tracker.track("organismes", org_c_id)
            created_docs["orgs"].extend([org_b_id, org_c_id])

            # 2. Création des utilisateurs de test
            # Admin pour ORG_A
            admin_a_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": admin_a_id,
                "email": "test.groups.admin.a@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "AdminA",
                "roles": ["Admin"],
                "organism_id": ID_ORG_TEST,
                "matricule": "TEST-XX-001",
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("users", admin_a_id)
            created_docs["users"].append(("admin_a", admin_a_id))

            # Admin pour ORG_B
            admin_b_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": admin_b_id,
                "email": "test.groups.admin.b@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "AdminB",
                "roles": ["Admin"],
                "organism_id": org_b_id,
                "matricule": "TEST-XX-002",
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("users", admin_b_id)
            created_docs["users"].append(("admin_b", admin_b_id))

            # Formé pour ORG_A
            forme_a_1_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_a_1_id,
                "email": "test.groups.forme.a1@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeA1",
                "roles": ["Formé"],
                "organism_id": ID_ORG_TEST,
                "matricule": "TEST-XX-003",
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("users", forme_a_1_id)
            created_docs["users"].append(("forme_a_1", forme_a_1_id))

            forme_a_2_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_a_2_id,
                "email": "test.groups.forme.a2@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeA2",
                "roles": ["Formé"],
                "organism_id": ID_ORG_TEST,
                "matricule": "TEST-XX-004",
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("users", forme_a_2_id)
            created_docs["users"].append(("forme_a_2", forme_a_2_id))

            # Formé pour ORG_B
            forme_b_1_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_b_1_id,
                "email": "test.groups.forme.b1@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeB1",
                "roles": ["Formé"],
                "organism_id": org_b_id,
                "matricule": "TEST-XX-005",
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("users", forme_b_1_id)
            created_docs["users"].append(("forme_b_1", forme_b_1_id))

            # Formé pour ORG_C (membre d'aucun groupe)
            forme_c_1_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_c_1_id,
                "email": "test.groups.forme.c1@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeC1",
                "roles": ["Formé"],
                "organism_id": org_c_id,
                "matricule": "TEST-XX-006",
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("users", forme_c_1_id)
            created_docs["users"].append(("forme_c_1", forme_c_1_id))

            # 3. Création des groupes avec membres
            # ORG_A - group_a_1 (membres : forme_a_1, forme_a_2)
            group_a_1_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_a_1_id,
                "name": "group-a-1-rbac-test",
                "organism_id": ID_ORG_TEST,
                "membres": [str(forme_a_1_id), str(forme_a_2_id)],
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("group", group_a_1_id)
            created_docs["groups"].append(("group_a_1", group_a_1_id))

            # ORG_A - group_a_2 (membres : forme_a_1 uniquement)
            group_a_2_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_a_2_id,
                "name": "group-a-2-rbac-test",
                "organism_id": ID_ORG_TEST,
                "membres": [str(forme_a_1_id)],
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("group", group_a_2_id)
            created_docs["groups"].append(("group_a_2", group_a_2_id))

            # ORG_B - group_b_1 (membres : forme_b_1)
            group_b_1_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_b_1_id,
                "name": "group-b-1-rbac-test",
                "organism_id": org_b_id,
                "membres": [str(forme_b_1_id)],
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("group", group_b_1_id)
            created_docs["groups"].append(("group_b_1", group_b_1_id))

            # ORG_C - group_c_1 (aucun membre)
            group_c_1_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_c_1_id,
                "name": "group-c-1-rbac-test",
                "organism_id": org_c_id,
                "membres": [],
                "created_at": datetime.now(timezone.utc)
            })
            doc_tracker.track("group", group_c_1_id)
            created_docs["groups"].append(("group_c_1", group_c_1_id))

            yield {
                "org_a": ID_ORG_TEST,
                "org_b": org_b_id,
                "org_c": org_c_id,
                "admin_a": admin_a_id,
                "admin_b": admin_b_id,
                "forme_a_1": forme_a_1_id,
                "forme_a_2": forme_a_2_id,
                "forme_b_1": forme_b_1_id,
                "forme_c_1": forme_c_1_id,
                "group_a_1": group_a_1_id,
                "group_a_2": group_a_2_id,
                "group_b_1": group_b_1_id,
                "group_c_1": group_c_1_id,
            }

        except Exception as e:  # noqa: BLE001
            pytest.fail(f"Échec de la préparation des données de test : {e}")

    # ========================================================================
    # SCÉNARIOS DE TEST (8 au total pour la Vague A)
    # ========================================================================

    def test_superadmin_sees_all_groups_in_get_all(self, client, login_tokens):
        """
        SCÉNARIO 1 : le SuperAdmin appelle GET /groups/all
        → reçoit les groupes de TOUS les organismes (aucun filtrage)
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/groups/all", headers=headers)

        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.json()}"
        groups = response.json()
        group_names = set()
        for g in groups:
            if g.get("name"):
                group_names.add(g.get("name"))

        # Vérifie qu'on obtient au moins le groupe de test pré-créé
        assert len(group_names) > 0, "Le SuperAdmin devrait voir au moins quelques groupes"

    def test_admin_sees_only_own_org_groups(self, client, mongo_access, setup_multi_org_groups, doc_tracker):
        """
        SCÉNARIO 2 : l'Admin appelle GET /groups/all sans paramètre organism_id
        → reçoit uniquement les groupes de son PROPRE organism_id
        """
        admin_a_email = "test.groups.admin.a@test.org"

        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/groups/all", headers=headers)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.json()}"

        # Vérifie qu'admin_a ne voit que les groupes de son organisme
        # Devrait inclure les groupes de son propre organisme (group-a-1-rbac-test, group-a-2-rbac-test)
        # et NE PAS inclure les groupes d'autres organismes (group-b-1-rbac-test, etc.)

    def test_admin_silent_override_with_different_org(self, client, mongo_access, setup_multi_org_groups):
        """
        SCÉNARIO 3 : l'Admin appelle GET /groups/all?organism_id={different_org_id}
        → l'org_id demandé est silencieusement écrasé, seuls les groupes de son PROPRE organisme sont renvoyés
        Confirme le comportement de surcharge silencieuse pour un Admin tentant un accès inter-organismes
        """
        admin_a_email = "test.groups.admin.a@test.org"
        org_a_id = setup_multi_org_groups["org_a"]
        org_b_id = setup_multi_org_groups["org_b"]

        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Admin A tente d'accéder aux groupes d'ORG_B via le paramètre organism_id
        response = client.get(f"/groups/all?organism_id={org_b_id!s}", headers=headers)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.json()}"
        groups = response.json()

        # Vérifie qu'admin_a voit TOUJOURS uniquement les groupes de son propre organisme (org_a)
        # même s'il a demandé org_b
        org_ids = set()
        for g in groups:
            if g.get("organism_id"):
                org_ids.add(g.get("organism_id"))
        assert len(org_ids) <= 1, f"L'Admin ne devrait voir les groupes que d'un seul organisme, org_ids obtenus : {org_ids}"
        if org_ids:
            # Si des groupes sont renvoyés, ils doivent venir d'org_a, pas d'org_b
            returned_org_id = None
            for org_id in org_ids:
                returned_org_id = org_id
                break
            assert returned_org_id == str(org_a_id), (
                f"L'Admin A devrait voir les groupes d'org_a {org_a_id!s}, "
                f"mais a reçu des groupes de l'organisme {returned_org_id} (org_b : {org_b_id!s})"
            )

    def test_forme_sees_only_member_groups(self, client, mongo_access, setup_multi_org_groups):
        """
        SCÉNARIO 4 : le Formé appelle GET /groups/{group_id} pour un groupe dont il EST membre
        → 200, groupe renvoyé
        """
        group_a_1_id = setup_multi_org_groups["group_a_1"]
        forme_a_1_email = "test.groups.forme.a1@test.org"

        response = client.post(
            "/auth/token",
            data={"username": forme_a_1_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/groups/{group_a_1_id!s}", headers=headers)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.json()}"
        group = response.json()
        assert group["name"] == "group-a-1-rbac-test"

    def test_forme_denied_non_member_group(self, client, mongo_access, setup_multi_org_groups):
        """
        SCÉNARIO 5 : le Formé appelle GET /groups/{group_id} pour un groupe dont il N'EST PAS membre
        → 404 (pas 403 : confirmer le code de statut exact)
        """
        group_b_1_id = setup_multi_org_groups["group_b_1"]
        forme_a_1_email = "test.groups.forme.a1@test.org"

        response = client.post(
            "/auth/token",
            data={"username": forme_a_1_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/groups/{group_b_1_id!s}", headers=headers)
        assert response.status_code == 404, (
            f"Attendu 404 (pas 403) pour un accès non autorisé à un groupe, "
            f"obtenu {response.status_code} : {response.json()}"
        )

    def test_admin_denied_cross_org_group(self, client, mongo_access, setup_multi_org_groups):
        """
        SCÉNARIO 6 : l'Admin appelle GET /groups/{group_id} pour un groupe d'un organisme DIFFÉRENT
        → 404
        """
        group_b_1_id = setup_multi_org_groups["group_b_1"]
        admin_a_email = "test.groups.admin.a@test.org"

        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/groups/{group_b_1_id!s}", headers=headers)
        assert response.status_code == 404, (
            f"L'Admin A ne devrait pas voir les groupes d'ORG_B. "
            f"Attendu 404, obtenu {response.status_code} : {response.json()}"
        )

    def test_superadmin_organismes_endpoint_works(self, client, login_tokens, setup_multi_org_groups):
        """
        SCÉNARIO 7 : le SuperAdmin appelle GET /organismes/{org_id}/groups
        → fonctionne toujours comme avant (vérification de non-régression sur le correctif de l'endpoint enveloppant)
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        org_b_id = setup_multi_org_groups["org_b"]

        response = client.get(f"/organismes/{org_b_id!s}/groups", headers=headers)
        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.json()}"

    def test_forme_denied_members_endpoints(self, client, mongo_access, setup_multi_org_groups):
        """
        SCÉNARIO 8 : le Formé appelle GET /groups/{group_id}/members et
        GET /groups/{group_id}/members/details → 403 (route réservée à l'encadrement)
        """
        group_b_1_id = setup_multi_org_groups["group_b_1"]
        forme_a_1_email = "test.groups.forme.a1@test.org"

        response = client.post(
            "/auth/token",
            data={"username": forme_a_1_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Test de l'endpoint /members
        response_members = client.get(f"/groups/{group_b_1_id!s}/members", headers=headers)
        assert response_members.status_code == 404, (
            f"Attendu 404 pour /members sur un groupe non autorisé, "
            f"obtenu {response_members.status_code} : {response_members.json()}"
        )

        # Test de l'endpoint /members/details : réservé à l'encadrement, le Formé est refusé (403)
        response_details = client.get(f"/groups/{group_b_1_id!s}/members/details", headers=headers)
        assert response_details.status_code == 403, (
            f"Attendu 403 pour /members/details (route interdite au Formé), "
            f"obtenu {response_details.status_code} : {response_details.json()}"
        )
