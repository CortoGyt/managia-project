"""Tests de la numérotation des factures : clé de compteur, formatage et analyse des numéros."""

import pytest
from app.utils.facture.numerotation import (
    ANNEE_MAX,
    ANNEE_MIN,
    analyser_numero,
    cle_compteur,
    formater_numero,
)

# ---------- cle_compteur ----------

def test_cle_compteur():
    assert cle_compteur("facture", 2026) == "facture-2026"
    assert cle_compteur("avoir", 2027) == "avoir-2027"


def test_cle_compteur_type_inconnu_refuse():
    with pytest.raises(ValueError):
        cle_compteur("devis", 2026)


@pytest.mark.parametrize("annee", [ANNEE_MIN - 1, ANNEE_MAX + 1, 26, 0, -2026])
def test_cle_compteur_annee_hors_bornes_refusee(annee):
    with pytest.raises(ValueError):
        cle_compteur("facture", annee)


@pytest.mark.parametrize("annee", ["2026", 2026.0, None, True])
def test_cle_compteur_annee_non_entiere_refusee(annee):
    with pytest.raises(ValueError):
        cle_compteur("facture", annee)


# ---------- formater_numero ----------

@pytest.mark.parametrize(
    "type_document, annee, sequence, attendu",
    [
        ("facture", 2026, 1, "F-2026-001"),
        ("facture", 2026, 12, "F-2026-012"),
        ("facture", 2026, 999, "F-2026-999"),
        ("facture", 2026, 1000, "F-2026-1000"),
        ("avoir", 2026, 1, "A-2026-001"),
        ("avoir", 2030, 45, "A-2030-045"),
    ],
)
def test_formater_numero(type_document, annee, sequence, attendu):
    assert formater_numero(type_document, annee, sequence) == attendu


@pytest.mark.parametrize("sequence", [0, -1, 1.0, "1", None, True])
def test_formater_numero_sequence_invalide_refusee(sequence):
    with pytest.raises(ValueError):
        formater_numero("facture", 2026, sequence)


def test_formater_numero_type_ou_annee_invalide_refuse():
    with pytest.raises(ValueError):
        formater_numero("devis", 2026, 1)
    with pytest.raises(ValueError):
        formater_numero("facture", 1999, 1)


# ---------- analyser_numero ----------

def test_analyser_numero():
    assert analyser_numero("F-2026-001") == ("facture", 2026, 1)
    assert analyser_numero("A-2026-045") == ("avoir", 2026, 45)
    assert analyser_numero("F-2026-1000") == ("facture", 2026, 1000)


def test_aller_retour_formater_puis_analyser():
    for type_document in ("facture", "avoir"):
        for annee in (2026, 2027, 2100):
            for sequence in (1, 9, 10, 99, 100, 999, 1000, 12345):
                numero = formater_numero(type_document, annee, sequence)
                assert analyser_numero(numero) == (type_document, annee, sequence)


@pytest.mark.parametrize(
    "numero",
    [
        "",
        "F-2026",
        "F-2026-001-2",
        "X-2026-001",
        "f-2026-001",
        "F-26-001",
        "F-20266-001",
        "F-2026-01",
        "F-2026-00a",
        "F-2026-000",
        "F-1999-001",
        "F-٢٠٢٦-001",
        "F-2026-٠٠١",
        None,
        2026,
    ],
)
def test_analyser_numero_invalide_refuse(numero):
    with pytest.raises(ValueError):
        analyser_numero(numero)
