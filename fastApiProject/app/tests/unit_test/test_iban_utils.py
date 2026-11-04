"""Tests de la validation et de la normalisation des IBAN."""

import pytest
from app.utils.facture.iban_utils import iban_valide, normaliser_iban


@pytest.mark.parametrize(
    "iban",
    [
        "FR7630006000011234567890189",
        "FR76 3000 6000 0112 3456 7890 189",
        "fr76 3000 6000 0112 3456 7890 189",
        "GB82WEST12345698765432",
        "DE89370400440532013000",
    ],
)
def test_iban_valides(iban):
    assert iban_valide(iban) is True


@pytest.mark.parametrize(
    "iban",
    [
        "FR7630006000011234567890188",   # clé de contrôle incorrecte
        "FR76300060000112345678901",     # trop court pour un IBAN français
        "FR76300060000112345678901890",  # trop long pour un IBAN français
        "GB82WEST1234569876543",         # clé incorrecte (un chiffre manquant)
        "1234567890123456",              # ne commence pas par un code pays
        "FR76 3000 6000 0112 3456 789é 189",
        "",
    ],
)
def test_iban_invalides(iban):
    assert iban_valide(iban) is False


def test_iban_refuse_un_non_texte():
    assert iban_valide(None) is False
    assert iban_valide(123) is False


def test_normaliser_iban():
    assert normaliser_iban("fr76 3000 6000 0112 3456 7890 189") == "FR7630006000011234567890189"
