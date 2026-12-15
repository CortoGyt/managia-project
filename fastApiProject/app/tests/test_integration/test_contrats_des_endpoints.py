"""
Réponses d'erreur des endpoints de groupes et de sessions : identifiant mal formé (400),
ressource absente (404), champ interdit (422).
"""


class TestContratsDesGroupes:

    def test_un_identifiant_de_groupe_mal_forme_renvoie_400_et_non_500(self, client_authentifie):
        response = client_authentifie.get("/groups/not-a-valid-objectid")
        assert response.status_code == 400, response.text

    def test_un_groupe_absent_renvoie_404_et_non_500(self, client_authentifie, objectid_valide_mais_absent):
        response = client_authentifie.get(f"/groups/{objectid_valide_mais_absent}")
        assert response.status_code == 404, response.text

    def test_ajouter_un_membre_avec_un_identifiant_invalide_renvoie_400(
        self, client_authentifie, fabrique_groupe_en_base, org_id_str
    ):
        groupe = fabrique_groupe_en_base(name="Groupe contrat membres", organism_id=org_id_str)

        response = client_authentifie.post(f"/groups/{groupe['_id']}/members/not-a-valid-objectid")

        assert response.status_code == 400, response.text

    def test_modifier_l_organisme_d_un_groupe_est_refuse(self, client_authentifie, fabrique_groupe_en_base, org_id_str):
        """organism_id ne fait pas partie des champs modifiables : le modèle le rejette (extra='forbid')."""
        groupe = fabrique_groupe_en_base(name="Groupe contrat organisme", organism_id=org_id_str)

        response = client_authentifie.put(
            f"/groups/{groupe['_id']}",
            json={"name": "Nouveau nom", "organism_id": "different-org-id"},
        )

        assert response.status_code == 422, response.text
        assert response.json()["error"] == "validation_error"


class TestContratsDesSessions:

    def test_un_identifiant_de_session_mal_forme_renvoie_400_et_non_500(self, client_authentifie):
        response = client_authentifie.get("/sessions/get/not-a-valid-objectid")
        assert response.status_code == 400, response.text
