"""
Test de B7 (audit du 30/10/2026) : le CORS autorise PATCH, comme les autres méthodes utilisées par l'API.

Avant le correctif, la requête préalable (preflight) d'un navigateur pour un PATCH venant du front en local
(http://localhost:3000) recevait un 400 : PATCH /factures/{id} était donc inutilisable depuis le front
dès que l'origine diffère de celle de l'API. Le preflight est traité par le middleware CORS avant le routage,
l'identifiant de facture utilisé ici n'a donc pas besoin d'exister.
"""

import pytest

ORIGINE = "http://localhost:3000"


def _preflight(client, methode):
    return client.options(
        "/factures/identifiant-quelconque",
        headers={"Origin": ORIGINE, "Access-Control-Request-Method": methode},
    )


class TestMethodesCors:
    @pytest.mark.parametrize("methode", ["GET", "POST", "PUT", "PATCH", "DELETE"])
    def test_les_methodes_de_l_api_sont_autorisees(self, client, methode):
        reponse = _preflight(client, methode)

        assert reponse.status_code == 200, reponse.text
        autorisees = [m.strip() for m in reponse.headers["access-control-allow-methods"].split(",")]
        assert methode in autorisees
        assert reponse.headers["access-control-allow-origin"] == ORIGINE

    def test_une_methode_non_listee_est_refusee(self, client):
        reponse = _preflight(client, "TRACE")

        assert reponse.status_code == 400, reponse.text
