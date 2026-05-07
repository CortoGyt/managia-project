import pytest


@pytest.mark.stats
class TestStatsEndpoints:
    """Tests for the /stats endpoints (global usage aggregation)."""

    def test_global_usage_requires_auth(self, client):
        """Unauthenticated request to /stats/global-usage must be rejected."""
        response = client.get("/stats/global-usage")
        assert response.status_code in [401, 403]

    def test_global_usage_returns_data(self, client, login_tokens):
        """Authenticated user gets a valid response from the global usage endpoint."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/stats/global-usage", headers=headers)
        assert response.status_code == 200
        data = response.json()
        # Response is a dict with at minimum a cost or count summary
        assert isinstance(data, dict)

    def test_global_usage_accessible_to_formateur(self, client, login_tokens):
        """Formateur role can access their own global usage stats."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.get("/stats/global-usage", headers=headers)
        assert response.status_code == 200

    def test_global_usage_accessible_to_student(self, client, login_tokens):
        """Student (Formé) role can access their own global usage stats."""
        headers = {"Authorization": f"Bearer {login_tokens['student']}"}
        response = client.get("/stats/global-usage", headers=headers)
        assert response.status_code == 200
