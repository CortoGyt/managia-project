"""Tests du CORS : méthodes autorisées pour le front et origines acceptées.

La requête préalable (preflight) d'un navigateur est traitée par le middleware CORS avant le routage :
l'identifiant de facture utilisé ici n'a pas besoin d'exister. PATCH sert à modifier un brouillon de facture
depuis le front, d'où la route choisie.
"""

ORIGINE = "http://localhost:3000"
METHODES_DE_L_API = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def _preflight(client, methode, origine=ORIGINE):
    return client.options(
        "/factures/identifiant-quelconque",
        headers={"Origin": origine, "Access-Control-Request-Method": methode},
    )


class TestCors:
    def test_les_methodes_de_l_api_sont_autorisees(self, client):
        """Une seule requête préalable suffit : la réponse liste toutes les méthodes autorisées."""
        reponse = _preflight(client, "PATCH")

        assert reponse.status_code == 200, reponse.text
        autorisees = [m.strip() for m in reponse.headers["access-control-allow-methods"].split(",")]
        for methode in METHODES_DE_L_API:
            assert methode in autorisees
        assert reponse.headers["access-control-allow-origin"] == ORIGINE

    def test_une_methode_non_listee_est_refusee(self, client):
        reponse = _preflight(client, "TRACE")

        assert reponse.status_code == 400, reponse.text

    def test_une_origine_inconnue_est_refusee(self, client):
        reponse = _preflight(client, "POST", origine="http://origine-inconnue.example")

        assert reponse.headers.get("access-control-allow-origin") is None
