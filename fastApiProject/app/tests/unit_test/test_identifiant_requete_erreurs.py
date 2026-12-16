"""
Les réponses d'erreur et leurs lignes de journal portent l'identifiant de la requête.

Le middleware de main.py crée un identifiant par requête (ou reprend l'en-tête X-Request-ID envoyé par le
client), le range dans request_id_var et le renvoie dans l'en-tête X-Request-ID. Les gestionnaires d'erreurs
lisent request_id_var : le corps de l'erreur et le journal portent donc le même identifiant que l'en-tête.
"""

import asyncio
import json
from unittest.mock import patch

import pytest
from app.core.error_handler import gestionnaire_exception_application
from app.core.exceptions import ValidationException
from app.core.logger import request_id_var
from starlette.requests import Request


@pytest.mark.auth
def test_erreur_de_validation_renvoie_l_identifiant_cree_par_le_middleware(client):
    reponse = client.post("/auth/token", data={})

    assert reponse.status_code == 422
    identifiant = reponse.headers["X-Request-ID"]
    assert identifiant not in ("", "unknown")
    assert reponse.json()["request_id"] == identifiant


@pytest.mark.auth
def test_erreur_de_validation_reprend_l_identifiant_envoye_par_le_client(client):
    reponse = client.post("/auth/token", data={}, headers={"X-Request-ID": "trace-123"})

    assert reponse.headers["X-Request-ID"] == "trace-123"
    assert reponse.json()["request_id"] == "trace-123"


def test_erreur_applicative_journalisee_avec_l_identifiant_de_la_requete():
    # Les loggers de l'app ne propagent pas vers la racine (caplog ne les voit pas) : on lit l'appel au logger
    requete = Request({"type": "http", "method": "GET", "path": "/", "headers": []})
    jeton = request_id_var.set("req-abc")
    try:
        with patch("app.core.error_handler.logger") as faux_logger:
            reponse = asyncio.run(gestionnaire_exception_application(requete, ValidationException("Valeur refusée")))
    finally:
        request_id_var.reset(jeton)

    assert json.loads(reponse.body)["request_id"] == "req-abc"
    assert "request_id=req-abc" in faux_logger.error.call_args.args[0]
