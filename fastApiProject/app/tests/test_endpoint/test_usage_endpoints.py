import pytest


@pytest.mark.usage
class TestUsageEndpoints:
    """Tests for the /usage endpoints (per-user and hierarchical usage reporting)."""

    def test_my_usage_requires_auth(self, client):
        """Unauthenticated request to /usage/my-usage must be rejected."""
        response = client.get("/usage/my-usage")
        assert response.status_code in [401, 403]

    def test_my_usage_returns_structure(self, client, login_tokens):
        """Authenticated user gets a valid UserGlobalUsage response structure."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/my-usage", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "details" in data
        assert isinstance(data["details"], list)

    def test_hierarchy_requires_auth(self, client):
        """Unauthenticated request to /usage/hierarchy must be rejected."""
        response = client.get("/usage/hierarchy")
        assert response.status_code in [401, 403]

    def test_hierarchy_returns_structure(self, client, login_tokens):
        """Hierarchy usage endpoint returns expected dict keys."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "access_level" in data

    def test_hierarchy_options_requires_auth(self, client):
        """Unauthenticated request to /usage/hierarchy-options must be rejected."""
        response = client.get("/usage/hierarchy-options")
        assert response.status_code in [401, 403]

    def test_hierarchy_options_returns_structure(self, client, login_tokens):
        """Hierarchy options endpoint returns a filterable dict."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy-options", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    def test_hierarchy_filtered_requires_auth(self, client):
        """Unauthenticated request to /usage/hierarchy-filtered must be rejected."""
        response = client.get("/usage/hierarchy-filtered")
        assert response.status_code in [401, 403]

    def test_hierarchy_filtered_no_filter(self, client, login_tokens):
        """Filtered endpoint with no query params falls back to role-based scope."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy-filtered", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "access_level" in data

    def test_hierarchy_scoping_by_role(self, client, login_tokens):
        """Each role sees data — formateur and student should not error, just see less."""
        for role in ["formateur", "student"]:
            headers = {"Authorization": f"Bearer {login_tokens[role]}"}
            response = client.get("/usage/hierarchy", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert "access_level" in data
