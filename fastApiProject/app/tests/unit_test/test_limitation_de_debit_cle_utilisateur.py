"""Limite de débit des générations : le quota est propre à chaque utilisateur connecté, à défaut à l'adresse IP."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from app.core.config import settings
from app.core.rate_limit import cle_utilisateur_ou_ip
from starlette.requests import Request

IP = "203.0.113.7"
EMAIL = "eleve@exemple.fr"


def _jeton(contenu, cle=None, duree=timedelta(minutes=5)):
    contenu = {**contenu, "exp": datetime.now(timezone.utc) + duree}
    return jwt.encode(contenu, cle or settings.SECRET_KEY.get_secret_value(), algorithm=settings.ALGORITHM)


def _requete(en_tetes=None):
    return Request({"type": "http", "method": "POST", "path": "/", "client": (IP, 5000), "headers": en_tetes or []})


@pytest.mark.parametrize(
    "nom_en_tete, gabarit",
    [(b"cookie", "access_token={}"), (b"authorization", "Bearer {}")],
    ids=["cookie", "en_tete"],
)
def test_l_utilisateur_connecte_a_sa_propre_cle_par_cookie_ou_en_tete(nom_en_tete, gabarit):
    jeton = _jeton({"sub": EMAIL})
    requete = _requete([(nom_en_tete, gabarit.format(jeton).encode())])

    assert cle_utilisateur_ou_ip(requete) == f"utilisateur:{EMAIL}"


def test_un_jeton_d_activation_ne_donne_pas_de_cle_utilisateur():
    jeton = _jeton({"sub": EMAIL, "session_name": "Session"})

    assert cle_utilisateur_ou_ip(_requete([(b"authorization", f"Bearer {jeton}".encode())])) == IP


@pytest.mark.parametrize(
    "en_tetes",
    [
        [],
        [(b"authorization", b"Bearer n-importe-quoi")],
        [(b"authorization", f"Bearer {_jeton({'sub': EMAIL}, cle='une-autre-cle-secrete-de-48-caracteres-xxxxxxxx')}".encode())],
        [(b"authorization", f"Bearer {_jeton({'sub': EMAIL}, duree=timedelta(minutes=-5))}".encode())],
    ],
    ids=["sans_jeton", "jeton_illisible", "mauvaise_signature", "jeton_expire"],
)
def test_sans_jeton_valide_on_retombe_sur_l_adresse_ip(en_tetes):
    assert cle_utilisateur_ou_ip(_requete(en_tetes)) == IP
