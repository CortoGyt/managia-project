import pytest


@pytest.mark.stats
class TestStatsEndpoints:
    """Tests des endpoints /stats (agrégation globale d'usage)."""

    def test_global_usage_requires_auth(self, client):
        """Une requête non authentifiée vers /stats/global-usage doit être rejetée."""
        response = client.get("/stats/global-usage")
        assert response.status_code in [401, 403]

    def test_global_usage_returns_data(self, client, login_tokens):
        """Un utilisateur authentifié obtient une réponse valide de l'endpoint d'usage global."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/stats/global-usage", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_global_usage_accessible_to_formateur(self, client, login_tokens):
        """Le rôle Formateur peut accéder à ses propres statistiques d'usage global."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.get("/stats/global-usage", headers=headers)
        assert response.status_code == 200

    def test_global_usage_accessible_to_student(self, client, login_tokens):
        """Le rôle Étudiant (Formé) peut accéder à ses propres statistiques d'usage global."""
        headers = {"Authorization": f"Bearer {login_tokens['student']}"}
        response = client.get("/stats/global-usage", headers=headers)
        assert response.status_code == 200
