"""Tests du calcul des bornes d'un mois pour la consommation (UsageCRUD) : sans mois, mois ordinaire,
passage de décembre à janvier."""

from datetime import datetime, timezone

from app.crud.usage_crud import UsageCRUD


def test_sans_mois_aucune_borne():
    assert UsageCRUD._bornes_du_mois(None) == (None, None)


def test_mois_ordinaire():
    assert UsageCRUD._bornes_du_mois("2026-10") == (
        datetime(2026, 10, 1, tzinfo=timezone.utc),
        datetime(2026, 11, 1, tzinfo=timezone.utc),
    )


def test_decembre_passe_a_l_annee_suivante():
    assert UsageCRUD._bornes_du_mois("2026-12") == (
        datetime(2026, 12, 1, tzinfo=timezone.utc),
        datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
