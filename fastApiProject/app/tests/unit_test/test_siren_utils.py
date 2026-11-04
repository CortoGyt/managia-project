"""Tests de la validation des SIREN et des SIRET."""

import pytest
from app.utils.facture.siren_siret_utils import siren_valide, siret_valide


@pytest.mark.parametrize("siren", ["552032534", "652014051", "732829320", "443061841"])
def test_siren_valides(siren):
    assert siren_valide(siren) is True


@pytest.mark.parametrize(
    "siren",
    [
        "123456789",   # clé de Luhn incorrecte
        "55203253",    # trop court
        "5520325340",  # trop long
        "55203253A",   # caractère non numérique
        "",
    ],
)
def test_siren_invalides(siren):
    assert siren_valide(siren) is False


def test_siren_refuse_un_non_texte():
    assert siren_valide(552032534) is False
    assert siren_valide(None) is False


def test_siret_valide():
    assert siret_valide("44306184100047") is True


@pytest.mark.parametrize(
    "siret",
    [
        "44306184100048",   # clé incorrecte
        "4430618410004",    # trop court
        "443061841000470",  # trop long
        "4430618410004A",   # caractère non numérique
    ],
)
def test_siret_invalides(siret):
    assert siret_valide(siret) is False


def test_siret_la_poste_controle_le_format_seulement():
    assert siret_valide("35600000000048") is True
    assert siret_valide("3560000000004") is False
