"""
Test des origines CORS : une origine listée dans ALLOWED_ORIGINS est acceptée, une autre refusée. Le comportement
est resté identique après le remplacement de la compréhension par une boucle for dans main.py (style du projet).
"""


class TestOriginesCors:
    def test_une_origine_listee_est_acceptee_et_une_autre_refusee(self, client):
        accepte = client.options(
            "/auth/token",
            headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
        )
        refuse = client.options(
            "/auth/token",
            headers={"Origin": "http://origine-inconnue.example", "Access-Control-Request-Method": "POST"},
        )

        assert accepte.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert refuse.headers.get("access-control-allow-origin") is None
