"""Tests des endpoints de consommation : hiérarchie et options de hiérarchie."""

import pytest

NIVEAU_D_ACCES_PAR_ROLE = (
    ("superadmin", "all_users"),
    ("admin", "organization"),
    ("formateur", "group"),
    ("student", "personal"),
)


@pytest.mark.usage
class TestEndpointsDeConsommation:
    """Tests des endpoints /usage (rapports d'usage par utilisateur et hiérarchiques)."""

    def test_hierarchie_renvoie_le_niveau_d_acces_de_chaque_role(self, client, tokens_de_connexion):
        """Chaque rôle obtient sa consommation, avec le niveau d'accès qui correspond à son périmètre."""
        for role, niveau_attendu in NIVEAU_D_ACCES_PAR_ROLE:
            headers = {"Authorization": f"Bearer {tokens_de_connexion[role]}"}
            response = client.get("/usage/hierarchy", headers=headers)
            assert response.status_code == 200, f"{role} : {response.text}"
            data = response.json()
            assert data["access_level"] == niveau_attendu, role
            assert "total_cost" in data
            assert "total_requests" in data

    def test_options_de_hierarchie_renvoient_les_filtres_disponibles(self, client, tokens_de_connexion):
        """L'endpoint des options hiérarchiques renvoie la liste des filtres disponibles."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/usage/hierarchy-options", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json()["available_filters"], list)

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
