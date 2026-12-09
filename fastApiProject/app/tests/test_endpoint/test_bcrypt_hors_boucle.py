"""
Test : la connexion et l'activation d'un compte vérifient ou hachent le mot de passe hors de la boucle d'événements.

bcrypt (coût 12) prend environ 365 ms par appel (mesuré au test de charge du 09/12/2026). Appelé directement
dans une route async, il figeait toute l'API : aucune autre requête n'était traitée pendant ce temps.
Les deux routes passent maintenant par run_in_threadpool : dans un thread du pool, aucune boucle ne tourne.
"""

import asyncio
from unittest.mock import patch

import pytest
from app.core.exceptions import AuthenticationException


def _boucle_en_cours() -> bool:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


@pytest.mark.auth
def test_connexion_verifie_le_mot_de_passe_hors_de_la_boucle(client):
    appels = []

    def authentifier(username, password):
        appels.append(_boucle_en_cours())
        raise AuthenticationException("Email ou mot de passe invalide")

    with patch("app.api.endpoints.login.auth_service.authentifier", side_effect=authentifier):
        reponse = client.post("/auth/token", data={"username": "hors-boucle@test.com", "password": "Essai123"})

    assert reponse.status_code == 401
    assert appels == [False]


@pytest.mark.auth
def test_activation_hache_le_mot_de_passe_hors_de_la_boucle(client):
    appels = []

    def finaliser_inscription(token, password):
        appels.append(_boucle_en_cours())
        return {"message": "ok"}

    with patch("app.api.endpoints.finalize_auth.auth_service.finaliser_inscription", side_effect=finaliser_inscription):
        reponse = client.post("/auth/finalize-signup", json={"token": "jeton", "password": "Essai123"})

    assert reponse.status_code == 200
    assert appels == [False]
