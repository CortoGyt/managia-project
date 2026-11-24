"""
Tests unitaires pour calendar_utils.py : calculs purs des bornes du mois civil.
"""

from datetime import date

import pytest
from app.utils.calendar_utils import obtenir_mois_calendaire_courant


class TestBornesDesMoisCalendaires:
    """Suite de tests pour obtenir_mois_calendaire_courant()."""

    def test_une_date_en_milieu_de_mois_renvoie_les_bornes_du_mois(self):
        """Une date en milieu de mois devrait renvoyer le 1er de ce mois jusqu'au 1er du mois suivant."""
        ref_date = date(2026, 3, 15)
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2026, 3, 1)
        assert end == date(2026, 4, 1)

    def test_une_date_au_1er_du_mois_renvoie_les_memes_bornes(self):
        """Une date au 1er du mois devrait renvoyer les mêmes bornes de mois."""
        ref_date = date(2026, 5, 1)
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2026, 5, 1)
        assert end == date(2026, 6, 1)

    def test_une_date_au_dernier_jour_du_mois_renvoie_les_bornes_du_mois(self):
        """Une date au dernier jour du mois devrait renvoyer les bornes de ce mois."""
        ref_date = date(2026, 3, 31)  # Mars compte 31 jours
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2026, 3, 1)
        assert end == date(2026, 4, 1)

    def test_decembre_bascule_sur_janvier_de_l_annee_suivante(self):
        """Une date de décembre devrait basculer sur janvier de l'année suivante."""
        ref_date = date(2026, 12, 25)
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2026, 12, 1)
        assert end == date(2027, 1, 1)

    def test_le_1er_decembre_renvoie_du_1er_decembre_au_1er_janvier(self):
        """Le 1er décembre devrait renvoyer du 1er décembre au 1er janvier."""
        ref_date = date(2026, 12, 1)
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2026, 12, 1)
        assert end == date(2027, 1, 1)

    def test_fevrier_d_une_annee_bissextile(self):
        """Février d'une année bissextile devrait renvoyer les bonnes bornes."""
        # 2024 est une année bissextile
        ref_date = date(2024, 2, 15)
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2024, 2, 1)
        assert end == date(2024, 3, 1)

    def test_fevrier_d_une_annee_non_bissextile(self):
        """Février d'une année non bissextile devrait renvoyer les bonnes bornes."""
        # 2023 n'est pas une année bissextile
        ref_date = date(2023, 2, 15)
        start, end = obtenir_mois_calendaire_courant(ref_date)
        assert start == date(2023, 2, 1)
        assert end == date(2023, 3, 1)

    def test_sans_date_de_reference_la_date_du_jour_est_utilisee(self):
        """En l'absence de reference_date, la date du jour devrait être utilisée."""
        # Ce test confirme simplement qu'aucune erreur n'est levée et que les bornes renvoyées sont valides
        start, end = obtenir_mois_calendaire_courant()
        # start devrait être le 1er du mois en cours, end le 1er du mois suivant
        today = date.today()
        expected_start = date(today.year, today.month, 1)
        if today.month == 12:
            expected_end = date(today.year + 1, 1, 1)
        else:
            expected_end = date(today.year, today.month + 1, 1)
        assert start == expected_start
        assert end == expected_end

    def test_bornes_des_douze_mois(self):
        """Vérifie les bornes de mois pour les 12 mois d'une année."""
        year = 2026
        expected_ends = [
            date(2026, 2, 1), date(2026, 3, 1), date(2026, 4, 1),
            date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1),
            date(2026, 8, 1), date(2026, 9, 1), date(2026, 10, 1),
            date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)
        ]
        for month in range(1, 13):
            ref_date = date(year, month, 15)
            start, end = obtenir_mois_calendaire_courant(ref_date)
            assert start == date(year, month, 1)
            assert end == expected_ends[month - 1]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
