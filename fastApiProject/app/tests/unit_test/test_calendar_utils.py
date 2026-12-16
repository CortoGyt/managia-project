"""
Tests unitaires de calendar_utils.obtenir_mois_calendaire_courant : bornes du mois civil
(du 1er du mois inclus au 1er du mois suivant exclu).
"""

from datetime import date

from app.utils.calendar_utils import obtenir_mois_calendaire_courant


class TestBornesDesMoisCalendaires:

    def test_une_date_au_1er_du_mois_renvoie_les_memes_bornes(self):
        start, end = obtenir_mois_calendaire_courant(date(2026, 5, 1))
        assert start == date(2026, 5, 1)
        assert end == date(2026, 6, 1)

    def test_une_date_au_dernier_jour_du_mois_renvoie_les_bornes_du_mois(self):
        start, end = obtenir_mois_calendaire_courant(date(2026, 3, 31))
        assert start == date(2026, 3, 1)
        assert end == date(2026, 4, 1)

    def test_le_1er_decembre_renvoie_du_1er_decembre_au_1er_janvier(self):
        start, end = obtenir_mois_calendaire_courant(date(2026, 12, 1))
        assert start == date(2026, 12, 1)
        assert end == date(2027, 1, 1)

    def test_sans_date_de_reference_la_date_du_jour_est_utilisee(self):
        start, end = obtenir_mois_calendaire_courant()
        today = date.today()
        if today.month == 12:
            expected_end = date(today.year + 1, 1, 1)
        else:
            expected_end = date(today.year, today.month + 1, 1)
        assert start == date(today.year, today.month, 1)
        assert end == expected_end

    def test_bornes_des_douze_mois(self):
        expected_ends = [
            date(2026, 2, 1), date(2026, 3, 1), date(2026, 4, 1),
            date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1),
            date(2026, 8, 1), date(2026, 9, 1), date(2026, 10, 1),
            date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1),
        ]
        for month in range(1, 13):
            start, end = obtenir_mois_calendaire_courant(date(2026, month, 15))
            assert start == date(2026, month, 1)
            assert end == expected_ends[month - 1]
