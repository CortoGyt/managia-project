"""Tests des endpoints de consommation : hiérarchie et options de hiérarchie."""

import pytest


@pytest.mark.usage
class TestEndpointsDeConsommation:
    """Tests des endpoints /usage (rapports d'usage par utilisateur et hiérarchiques)."""

    def test_hierarchie_refusee_sans_connexion(self, client):
        """Une requête non authentifiée vers /usage/hierarchy doit être rejetée."""
        response = client.get("/usage/hierarchy")
        assert response.status_code in [401, 403]

    def test_hierarchie_renvoie_les_cles_attendues(self, client, tokens_de_connexion):
        """L'endpoint d'usage hiérarchique renvoie les clés de dictionnaire attendues."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/usage/hierarchy", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "access_level" in data

    def test_options_de_hierarchie_refusees_sans_connexion(self, client):
        """Une requête non authentifiée vers /usage/hierarchy-options doit être rejetée."""
        response = client.get("/usage/hierarchy-options")
        assert response.status_code in [401, 403]

    def test_options_de_hierarchie_renvoient_un_dictionnaire_filtrable(self, client, tokens_de_connexion):
        """L'endpoint des options hiérarchiques renvoie un dictionnaire filtrable."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/usage/hierarchy-options", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    def test_hierarchie_avec_filtre_renvoie_la_consommation_de_l_entite_demandee(self, client, tokens_de_connexion):
        """Avec filter_type et filter_id, /usage/hierarchy renvoie la consommation de l'entité demandée."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get(
            "/usage/hierarchy",
            params={"filter_type": "user", "filter_id": "inconnu@example.com"},
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filtered_by"] == {"type": "user", "id": "inconnu@example.com"}
        assert data["total_requests"] == 0

    def test_hierarchie_accessible_a_chaque_role_avec_son_niveau_d_acces(self, client, tokens_de_connexion):
        """Chaque rôle voit des données : formateur et élève ne doivent pas échouer, juste voir moins."""
        for role in ["formateur", "student"]:
            headers = {"Authorization": f"Bearer {tokens_de_connexion[role]}"}
            response = client.get("/usage/hierarchy", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert "access_level" in data
