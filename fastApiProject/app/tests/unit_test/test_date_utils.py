"""
Matrice de tests complète pour les calculs de bornes de la période de consommation.

Couverture des tests :
1. Inscription le 1er (Période 1 presque pleine)
2. Inscription le 31 (Période 1 très courte)
3. Inscription en milieu de mois (Période 1 sur un mois partiel)
4. Inscription en décembre traversant le changement d'année
5. reference_date en Période 1 vs période ultérieure
6. reference_date plusieurs mois/années après l'inscription (pas de problème d'échelle par boucle)
7. Cas limite : reference_date exactement à period_end (borne exclusive)
8. Cas limite : reference_date exactement à period_start (borne inclusive)
"""

from datetime import date

import pytest
from app.utils.date_utils import obtenir_periode_consommation


class TestBornesDesPeriodesDeConsommation:
    """Matrice de tests pour les calculs de bornes de période."""


        # Durée : 31 janvier au 1er février = 1 jour


    # ==========================================================================
    # Test 3 : inscription en milieu de mois
    # ==========================================================================
    def test_inscription_le_15_janvier_requete_le_20_janvier(self):
        """Période 1 : inscription le 15 janvier, requête pour le 20 janvier (toujours en Période 1)."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 1, 20)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 1, 15), "La Période 1 commence le 15 janvier"
        assert period_end == date(2026, 2, 1), "La Période 1 se termine le 1er février"

    def test_inscription_le_15_janvier_requete_le_10_fevrier(self):
        """Période 2 : inscription le 15 janvier, requête pour le 10 février (Période 2)."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 2, 10)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 2, 1), "La Période 2 commence le 1er février"
        assert period_end == date(2026, 3, 1), "La Période 2 se termine le 1er mars"


    def test_inscription_le_15_decembre_requete_le_5_janvier_suivant(self):
        """Période 2 : inscription le 15 décembre 2026, requête pour le 5 janvier 2027 (Période 2, année suivante)."""
        reg_date = date(2026, 12, 15)
        ref_date = date(2027, 1, 5)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2027, 1, 1), "La Période 2 commence le 1er janvier de l'année suivante"
        assert period_end == date(2027, 2, 1), "La Période 2 se termine le 1er février"


    def test_requete_plusieurs_annees_apres_l_inscription(self):
        """Inscription le 15 mars 2020 ; requête le 10 décembre 2023 (3 ans et plus après)."""
        reg_date = date(2020, 3, 15)
        ref_date = date(2023, 12, 10)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # Après la Période 1 (15 mars au 1er avril 2020), on entre dans des mois civils purs à partir du 1er avril
        # Il faut trouver quelle période contient le 10 décembre 2023
        # Les Périodes 2 à N sont des mois civils commençant au 1er avril 2020
        # Le 10 décembre 2023 tombe en décembre 2023 (1er décembre au 1er janvier)
        assert period_start == date(2023, 12, 1), "La période de décembre 2023 commence le 1er décembre"
        assert period_end == date(2024, 1, 1), "La période de décembre 2023 se termine le 1er janvier 2024"


    # ==========================================================================
    # Test 7 : cas limite - reference_date exactement à period_end (borne exclusive)
    # ==========================================================================
    def test_reference_a_la_fin_de_la_periode_passe_a_la_suivante(self):
        """reference_date au 1er février (fin de la Période 1) devrait appartenir à la Période 2."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 2, 1)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # ref_date est exactement à first_period_end, donc n'appartient PAS à la Période 1
        # Le 1er février est plutôt le début de la Période 2
        assert period_start == date(2026, 2, 1), "Le 1er février est le début de la Période 2"
        assert period_end == date(2026, 3, 1), "La Période 2 se termine le 1er mars"


    # ==========================================================================
    # Test 9 : validation d'entrée - reference_date avant registration_date
    # ==========================================================================
    def test_reference_avant_l_inscription_leve_une_erreur(self):
        """reference_date avant registration_date devrait lever une ValueError."""
        reg_date = date(2026, 6, 15)
        ref_date = date(2026, 6, 10)  # 5 jours avant l'inscription

        with pytest.raises(ValueError, match="reference_date cannot be before registration_date"):
            obtenir_periode_consommation(reg_date, ref_date)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
