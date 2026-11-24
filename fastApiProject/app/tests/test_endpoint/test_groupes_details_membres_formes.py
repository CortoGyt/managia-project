"""GET /groups/{id}/members/details : réservé à l'encadrement (SuperAdmin, Admin, Formateur)."""

import pytest
from bson import ObjectId


@pytest.mark.groups
class TestDetailsMembresReserveEncadrement:
    def test_forme_refuse_meme_sans_groupe_cible(self, client, entetes_forme):
        """Le contrôle de rôle passe avant toute recherche de groupe : 403 et non 404."""
        reponse = client.get(f"/groups/{ObjectId()}/members/details", headers=entetes_forme)
        assert reponse.status_code == 403

    def test_formateur_passe_le_controle_de_role(self, client, formateur_headers):
        """Un Formateur franchit le contrôle de rôle (404 : le groupe n'existe pas, pas 403)."""
        reponse = client.get(f"/groups/{ObjectId()}/members/details", headers=formateur_headers)
        assert reponse.status_code == 404

    def test_admin_passe_le_controle_de_role(self, client, entetes_admin):
        reponse = client.get(f"/groups/{ObjectId()}/members/details", headers=entetes_admin)
        assert reponse.status_code == 404

    def test_forme_garde_l_acces_aux_identifiants_de_son_groupe(self, client, entetes_forme):
        """/members (identifiants seuls, utilisés par le front) n'est pas modifié : 404 pour un groupe inconnu."""
        reponse = client.get(f"/groups/{ObjectId()}/members", headers=entetes_forme)
        assert reponse.status_code == 404
