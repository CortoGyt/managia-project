"""GET /groups/{id}/members/details : l'encadrement (Admin, Formateur) passe le contrôle de rôle."""

import pytest
from bson import ObjectId


@pytest.mark.groups
class TestDetailsMembresReserveEncadrement:
    def test_l_encadrement_passe_le_controle_de_role(self, client, formateur_headers, entetes_admin):
        """Formateur et Admin franchissent le contrôle de rôle (404 : le groupe n'existe pas, pas 403)."""
        reponse = client.get(f"/groups/{ObjectId()}/members/details", headers=formateur_headers)
        assert reponse.status_code == 404

        reponse = client.get(f"/groups/{ObjectId()}/members/details", headers=entetes_admin)
        assert reponse.status_code == 404
