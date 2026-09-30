from datetime import datetime, timezone

import pytest
from bson import ObjectId


@pytest.mark.usage
class TestUsageEndpoints:
    """Tests des endpoints /usage (rapports d'usage par utilisateur et hiérarchiques)."""

    def test_my_usage_requires_auth(self, client):
        """Une requête non authentifiée vers /usage/my-usage doit être rejetée."""
        response = client.get("/usage/my-usage")
        assert response.status_code in [401, 403]

    def test_my_usage_returns_structure(self, client, login_tokens):
        """Un utilisateur authentifié obtient une structure de réponse UserGlobalUsage valide."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/my-usage", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "details" in data
        assert isinstance(data["details"], list)

    def test_hierarchy_requires_auth(self, client):
        """Une requête non authentifiée vers /usage/hierarchy doit être rejetée."""
        response = client.get("/usage/hierarchy")
        assert response.status_code in [401, 403]

    def test_hierarchy_returns_structure(self, client, login_tokens):
        """L'endpoint d'usage hiérarchique renvoie les clés de dictionnaire attendues."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "access_level" in data

    def test_hierarchy_options_requires_auth(self, client):
        """Une requête non authentifiée vers /usage/hierarchy-options doit être rejetée."""
        response = client.get("/usage/hierarchy-options")
        assert response.status_code in [401, 403]

    def test_hierarchy_options_returns_structure(self, client, login_tokens):
        """L'endpoint des options hiérarchiques renvoie un dictionnaire filtrable."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy-options", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    def test_hierarchy_filtered_requires_auth(self, client):
        """Une requête non authentifiée vers /usage/hierarchy-filtered doit être rejetée."""
        response = client.get("/usage/hierarchy-filtered")
        assert response.status_code in [401, 403]

    def test_hierarchy_filtered_no_filter(self, client, login_tokens):
        """L'endpoint filtré sans paramètre de requête retombe sur le périmètre basé sur le rôle."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy-filtered", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "access_level" in data

    def test_hierarchy_scoping_by_role(self, client, login_tokens):
        """Chaque rôle voit des données : formateur et élève ne doivent pas échouer, juste voir moins."""
        for role in ["formateur", "student"]:
            headers = {"Authorization": f"Bearer {login_tokens[role]}"}
            response = client.get("/usage/hierarchy", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert "access_level" in data

    def test_my_current_month_usage_requires_auth(self, client):
        """Une requête non authentifiée vers /usage/my-current-month doit être rejetée."""
        response = client.get("/usage/my-current-month")
        assert response.status_code in [401, 403]

    def test_my_current_month_usage_returns_structure(self, client, login_tokens):
        """Un utilisateur authentifié obtient une réponse UserGlobalUsage valide pour le mois en cours."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/my-current-month", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "details" in data
        assert isinstance(data["details"], list)

    def test_my_current_month_usage_only_current_user(self, client, login_tokens, mongo_access, doc_tracker):
        """L'endpoint d'usage du mois en cours renvoie UNIQUEMENT les enregistrements de l'utilisateur authentifié, pas ceux des autres."""
        # ============================================================
        # PRÉPARATION : création de deux utilisateurs distincts avec des enregistrements d'usage
        # ============================================================
        user_a_email = "test.formateur@test.com"  # Rôle Formateur
        user_b_email = "test.forme@test.com"      # Rôle Formé/élève

        # Récupère les jetons des deux utilisateurs
        token_a = login_tokens["formateur"]
        token_b = login_tokens["student"]
        assert token_a, "Jeton du formateur non disponible"
        assert token_b, "Jeton de l'élève non disponible"

        # Ancré au jour 1 du mois en cours pour que ce test ne dépende jamais
        # du mois d'exécution réel (un mois codé en dur expire silencieusement).
        month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Création des enregistrements d'usage pour l'Utilisateur A (formateur) dans le mois en cours
        # Ces enregistrements doivent apparaître lorsque l'Utilisateur A appelle l'endpoint
        user_a_records = [
            {
                "user_email": user_a_email,
                "modelused": "gpt-4",
                "cost": 1.5,
                "tokens_in": 100,
                "tokens_out": 50,
                "created_at": month_start.replace(hour=10, minute=30)  # jour 1, mois en cours
            },
            {
                "user_email": user_a_email,
                "modelused": "dall-e-3",
                "cost": 2.0,
                "tokens_in": 100,
                "tokens_out": 0,
                "created_at": month_start.replace(hour=14, minute=45)  # jour 1, mois en cours
            }
        ]

        # Création des enregistrements d'usage pour l'Utilisateur B (élève) dans le mois en cours
        # Ces enregistrements ne doivent PAS apparaître lorsque l'Utilisateur A appelle l'endpoint
        user_b_records = [
            {
                "user_email": user_b_email,
                "modelused": "gpt-3.5",
                "cost": 0.8,
                "tokens_in": 50,
                "tokens_out": 25,
                "created_at": month_start.replace(hour=11, minute=0)  # jour 1, mois en cours
            },
            {
                "user_email": user_b_email,
                "modelused": "mistral-small",
                "cost": 1.0,
                "tokens_in": 75,
                "tokens_out": 30,
                "created_at": month_start.replace(hour=16, minute=30)  # jour 1, mois en cours
            }
        ]

        # Insertion des enregistrements de l'Utilisateur A
        for rec in user_a_records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Insertion des enregistrements de l'Utilisateur B
        for rec in user_b_records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # ============================================================
        # TEST : l'Utilisateur A appelle l'endpoint et on vérifie l'isolation des données
        # ============================================================
        headers_a = {"Authorization": f"Bearer {token_a}"}
        response = client.get("/usage/my-current-month", headers=headers_a)
        assert response.status_code == 200

        data = response.json()
        assert "total_cost" in data, "total_cost manquant dans la réponse"
        assert "total_requests" in data, "total_requests manquant dans la réponse"
        assert "details" in data, "details manquant dans la réponse"

        # ============================================================
        # ASSERTIONS : uniquement les données de l'Utilisateur A, pas celles de l'Utilisateur B
        # ============================================================
        details = data["details"]

        # Doit contenir exactement 2 enregistrements (ceux de l'Utilisateur A)
        assert len(details) == 2, f"2 enregistrements attendus pour l'Utilisateur A, {len(details)} obtenus"

        # Extraction des noms de modèles du résultat
        result_models = []
        for item in details:
            result_models.append(item["modelused"])
        result_models = sorted(result_models)
        expected_models = sorted(["gpt-4", "dall-e-3"])
        assert result_models == expected_models, \
            f"L'Utilisateur A devrait avoir des enregistrements pour {expected_models}, mais a obtenu {result_models}"

        # Vérifie que les coûts correspondent exactement aux enregistrements de l'Utilisateur A
        result_costs = []
        for item in details:
            result_costs.append(item["cost"])
        result_costs = sorted(result_costs)
        expected_costs = sorted([1.5, 2.0])
        assert result_costs == expected_costs, \
            f"Les coûts de l'Utilisateur A devraient être {expected_costs}, mais sont {result_costs}"

        # Vérifie que les enregistrements distinctifs de l'Utilisateur B ne figurent PAS dans le résultat
        result_models_set = set()
        for item in details:
            result_models_set.add(item["modelused"])
        user_b_models = {"gpt-3.5", "mistral-small"}
        assert not (user_b_models & result_models_set), \
            f"Le résultat de l'Utilisateur A ne devrait pas contenir les modèles de l'Utilisateur B {user_b_models}, mais contient {result_models_set}"

        # Vérifie que total_cost correspond bien à la somme des enregistrements de l'Utilisateur A uniquement
        expected_total_cost = 1.5 + 2.0
        assert data["total_cost"] == round(expected_total_cost, 4), \
            f"total_cost attendu {round(expected_total_cost, 4)}, obtenu {data['total_cost']}"

        # ============================================================
        # VÉRIFICATION DE SYMÉTRIE : l'Utilisateur B ne voit lui aussi que ses propres données
        # ============================================================
        headers_b = {"Authorization": f"Bearer {token_b}"}
        response_b = client.get("/usage/my-current-month", headers=headers_b)
        assert response_b.status_code == 200

        data_b = response_b.json()
        details_b = data_b["details"]

        # L'Utilisateur B devrait voir exactement ses 2 enregistrements
        assert len(details_b) == 2, f"2 enregistrements attendus pour l'Utilisateur B, {len(details_b)} obtenus"

        # Vérifie que l'Utilisateur B voit bien ses propres enregistrements
        result_models_b = []
        for item in details_b:
            result_models_b.append(item["modelused"])
        result_models_b = sorted(result_models_b)
        expected_models_b = sorted(["gpt-3.5", "mistral-small"])
        assert result_models_b == expected_models_b, \
            f"L'Utilisateur B devrait avoir des enregistrements pour {expected_models_b}, mais a obtenu {result_models_b}"

        # Vérifie que le total_cost de l'Utilisateur B est correct
        expected_total_cost_b = 0.8 + 1.0
        assert data_b["total_cost"] == round(expected_total_cost_b, 4), \
            f"total_cost de l'Utilisateur B attendu {round(expected_total_cost_b, 4)}, obtenu {data_b['total_cost']}"

        # Point le plus important : le résultat de l'Utilisateur B ne contient PAS les enregistrements distinctifs de l'Utilisateur A
        result_costs_b = []
        for item in details_b:
            result_costs_b.append(item["cost"])
        result_costs_b = sorted(result_costs_b)
        user_a_costs = {1.5, 2.0}
        result_costs_b_set = set(result_costs_b)
        assert not (user_a_costs & result_costs_b_set), \
            f"Le résultat de l'Utilisateur B ne devrait pas contenir les valeurs de coût de l'Utilisateur A {user_a_costs}, mais contient {result_costs_b_set}"
