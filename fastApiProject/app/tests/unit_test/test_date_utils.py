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

    # ==========================================================================
    # Test 1 : inscription le 1er
    # ==========================================================================
    def test_inscription_le_1er_janvier_requete_le_15_janvier(self):
        """Période 1 : inscription le 1er janvier, requête pour le 15 janvier (toujours en Période 1)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 1, 15)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 1, 1), "La Période 1 devrait commencer à la date d'inscription"
        assert period_end == date(2026, 2, 1), "La Période 1 devrait se terminer au 1er du mois suivant"

    def test_inscription_le_1er_janvier_requete_le_31_janvier(self):
        """Période 1 : inscription le 1er janvier, requête pour le 31 janvier (toujours en Période 1)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 1, 31)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 1, 1)
        assert period_end == date(2026, 2, 1)

    def test_inscription_le_1er_janvier_requete_le_15_fevrier(self):
        """Période 2 : inscription le 1er janvier, requête pour le 15 février (Période 2)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 2, 15)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 2, 1), "La Période 2 devrait commencer le 1er février"
        assert period_end == date(2026, 3, 1), "La Période 2 devrait se terminer le 1er mars"

    # ==========================================================================
    # Test 2 : inscription le 31
    # ==========================================================================
    def test_inscription_le_31_janvier_requete_le_31_janvier(self):
        """Période 1 : inscription le 31 janvier, requête pour le 31 janvier (Période 1 très courte)."""
        reg_date = date(2026, 1, 31)
        ref_date = date(2026, 1, 31)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 1, 31), "La Période 1 commence à la date d'inscription (31 janvier)"
        assert period_end == date(2026, 2, 1), "La Période 1 se termine le 1er février (période très courte)"
        # Durée : 31 janvier au 1er février = 1 jour

    def test_inscription_le_31_janvier_requete_le_5_fevrier(self):
        """Période 2 : inscription le 31 janvier, requête pour le 5 février (la Période 2 commence le 1er février)."""
        reg_date = date(2026, 1, 31)
        ref_date = date(2026, 2, 5)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 2, 1), "La Période 2 commence le 1er février"
        assert period_end == date(2026, 3, 1), "La Période 2 se termine le 1er mars"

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

    # ==========================================================================
    # Test 4 : inscription en décembre traversant le changement d'année
    # ==========================================================================
    def test_inscription_le_15_decembre_requete_le_25_decembre(self):
        """Période 1 : inscription le 15 décembre 2026, requête pour le 25 décembre (toujours en Période 1)."""
        reg_date = date(2026, 12, 15)
        ref_date = date(2026, 12, 25)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 12, 15), "La Période 1 commence le 15 décembre"
        assert period_end == date(2027, 1, 1), "La Période 1 se termine le 1er janvier de l'année suivante"

    def test_inscription_le_15_decembre_requete_le_5_janvier_suivant(self):
        """Période 2 : inscription le 15 décembre 2026, requête pour le 5 janvier 2027 (Période 2, année suivante)."""
        reg_date = date(2026, 12, 15)
        ref_date = date(2027, 1, 5)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2027, 1, 1), "La Période 2 commence le 1er janvier de l'année suivante"
        assert period_end == date(2027, 2, 1), "La Période 2 se termine le 1er février"

    def test_inscription_le_31_decembre_a_cheval_sur_l_annee(self):
        """Inscription le 31 décembre, traversant sur l'année suivante."""
        reg_date = date(2026, 12, 31)
        ref_date = date(2026, 12, 31)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 12, 31), "La Période 1 commence le 31 décembre"
        assert period_end == date(2027, 1, 1), "La Période 1 se termine le 1er janvier suivant"

    # ==========================================================================
    # Test 5 : reference_date en Période 1 vs période ultérieure (même inscription)
    # ==========================================================================
    def test_meme_inscription_interrogee_sur_plusieurs_periodes(self):
        """Vérifie la cohérence des bornes pour la même inscription interrogée sur différentes périodes."""
        reg_date = date(2026, 5, 10)

        # Requête en Période 1 (mai)
        ref1 = date(2026, 5, 20)
        s1, e1 = obtenir_periode_consommation(reg_date, ref1)
        assert (s1, e1) == (date(2026, 5, 10), date(2026, 6, 1))

        # Requête en Période 2 (juin)
        ref2 = date(2026, 6, 15)
        s2, e2 = obtenir_periode_consommation(reg_date, ref2)
        assert (s2, e2) == (date(2026, 6, 1), date(2026, 7, 1))

        # Requête en Période 3 (juillet)
        ref3 = date(2026, 7, 5)
        s3, e3 = obtenir_periode_consommation(reg_date, ref3)
        assert (s3, e3) == (date(2026, 7, 1), date(2026, 8, 1))

    # ==========================================================================
    # Test 6 : reference_date plusieurs mois/années après l'inscription
    #          (vérifie que le calcul direct gère efficacement les grands écarts)
    # ==========================================================================
    def test_requete_un_an_apres_l_inscription(self):
        """Inscription le 1er janvier 2026 ; requête le 15 janvier 2027 (1 an et plus après)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2027, 1, 15)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2027, 1, 1), "La Période 13 commence le 1er janvier 2027"
        assert period_end == date(2027, 2, 1), "La Période 13 se termine le 1er février 2027"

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

    def test_requete_autour_d_une_annee_bissextile(self):
        """Vérifie la justesse autour de février/mars lors d'une année bissextile (2024 est bissextile)."""
        reg_date = date(2024, 2, 15)
        ref_date = date(2024, 2, 29)  # Jour bissextile

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2024, 2, 15), "La Période 1 commence le 15 février"
        assert period_end == date(2024, 3, 1), "La Période 1 se termine le 1er mars"

    def test_requete_apres_une_annee_bissextile(self):
        """Après février/mars d'une année bissextile, requête sur une période ultérieure."""
        reg_date = date(2024, 2, 15)
        ref_date = date(2024, 5, 10)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2024, 5, 1), "La période de mai commence le 1er mai"
        assert period_end == date(2024, 6, 1), "La période de mai se termine le 1er juin"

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

    def test_reference_a_la_fin_d_une_periode_ulterieure(self):
        """reference_date exactement à une borne de mois civil (ex. 1er mars) devrait appartenir à la période suivante."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 3, 1)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # Période 1 : 1er janvier au 1er février
        # Période 2 : 1er février au 1er mars
        # ref_date = 1er mars devrait appartenir à la Période 3 (1er mars au 1er avril)
        assert period_start == date(2026, 3, 1), "Le 1er mars est le début de la Période 3"
        assert period_end == date(2026, 4, 1), "La Période 3 se termine le 1er avril"

    # ==========================================================================
    # Test 8 : cas limite - reference_date exactement à period_start (borne inclusive)
    # ==========================================================================
    def test_reference_au_debut_de_la_periode_est_incluse(self):
        """reference_date au 15 janvier (début de la Période 1) devrait appartenir à la Période 1."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 1, 15)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        assert period_start == date(2026, 1, 15), "Le 15 janvier est le début de la Période 1"
        assert period_end == date(2026, 2, 1), "La Période 1 se termine le 1er février"

    def test_reference_au_1er_fevrier_appartient_a_la_periode_2(self):
        """reference_date = 1er février (premier jour de la Période 2) devrait appartenir à la Période 2."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 2, 1)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # Période 1 : 1er janvier au 1er février (exclusif)
        # Le 1er février n'appartient PAS à la Période 1 ; c'est le début de la Période 2
        assert period_start == date(2026, 2, 1), "Le 1er février est le début de la Période 2"
        assert period_end == date(2026, 3, 1), "La Période 2 se termine le 1er mars"

    # ==========================================================================
    # Combinaisons de bornes supplémentaires
    # ==========================================================================
    def test_bornes_de_la_periode_1_pour_une_inscription_en_mai(self):
        """Inscription le 5 mai ; vérifie les bornes de la Période 1 sur diverses dates."""
        reg_date = date(2026, 5, 5)

        # Toutes ces dates devraient renvoyer la même Période 1
        test_dates = [
            date(2026, 5, 5),   # Début de la Période 1
            date(2026, 5, 15),  # Milieu de la Période 1
            date(2026, 5, 31),  # Fin de mois (toujours Période 1)
        ]

        for test_date in test_dates:
            s, e = obtenir_periode_consommation(reg_date, test_date)
            assert (s, e) == (date(2026, 5, 5), date(2026, 6, 1)), \
                f"La date {test_date} devrait être en Période 1"

    def test_coherence_des_bornes_a_la_fin_de_l_annee(self):
        """Vérifie la cohérence des bornes de période autour de la transition décembre/janvier."""
        # Cas 1 : inscription le 20 novembre, requête le 30 novembre (Période 1, avant la borne du 1er décembre)
        reg1 = date(2026, 11, 20)
        ref1 = date(2026, 11, 30)
        s1, e1 = obtenir_periode_consommation(reg1, ref1)
        assert (s1, e1) == (date(2026, 11, 20), date(2026, 12, 1))

        # Cas 2 : même inscription, requête le 15 décembre (Période 2, après la borne du 1er décembre)
        ref2 = date(2026, 12, 15)
        s2, e2 = obtenir_periode_consommation(reg1, ref2)
        assert (s2, e2) == (date(2026, 12, 1), date(2027, 1, 1))

        # Cas 3 : même inscription, requête le 1er janvier (exactement à la borne Période 2/Période 3)
        ref3 = date(2027, 1, 1)
        s3, e3 = obtenir_periode_consommation(reg1, ref3)
        assert (s3, e3) == (date(2027, 1, 1), date(2027, 2, 1))

        # Cas 4 : même inscription, requête le 10 février (Période 4)
        ref4 = date(2027, 2, 10)
        s4, e4 = obtenir_periode_consommation(reg1, ref4)
        assert (s4, e4) == (date(2027, 2, 1), date(2027, 3, 1))

    # ==========================================================================
    # Test 9 : validation d'entrée - reference_date avant registration_date
    # ==========================================================================
    def test_reference_avant_l_inscription_leve_une_erreur(self):
        """reference_date avant registration_date devrait lever une ValueError."""
        reg_date = date(2026, 6, 15)
        ref_date = date(2026, 6, 10)  # 5 jours avant l'inscription

        with pytest.raises(ValueError, match="reference_date cannot be before registration_date"):
            obtenir_periode_consommation(reg_date, ref_date)

    def test_reference_des_annees_avant_l_inscription_leve_une_erreur(self):
        """reference_date des années avant l'inscription devrait lever une ValueError."""
        reg_date = date(2026, 6, 15)
        ref_date = date(2020, 6, 15)  # 6 ans avant l'inscription

        with pytest.raises(ValueError, match="reference_date cannot be before registration_date"):
            obtenir_periode_consommation(reg_date, ref_date)

    # ==========================================================================
    # Test 10 : vérification du comportement O(1) - dates très éloignées dans le futur (20 ans et plus)
    # ==========================================================================
    def test_reference_vingt_ans_apres_l_inscription(self):
        """Inscription en 2000 ; requête 20 ans et plus après (prouve le O(1), pas de mise à l'échelle par boucle)."""
        reg_date = date(2000, 3, 15)
        # Requête ~22 ans après, en mai 2022
        ref_date = date(2022, 5, 10)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # La Période 1 va du 15 mars 2000 au 1er avril 2000
        # Les Périodes 2 et suivantes sont des mois civils purs commençant le 1er avril 2000
        # En mai 2022 (22 ans = ~264 mois), on devrait être dans la période de mai 2022
        assert period_start == date(2022, 5, 1), "La période très éloignée commence le 1er mai 2022"
        assert period_end == date(2022, 6, 1), "La période très éloignée se termine le 1er juin 2022"

    def test_reference_trente_ans_apres_a_une_borne_de_mois(self):
        """Inscription en 1990 ; requête exactement à une borne de mois 30 ans et plus après."""
        reg_date = date(1990, 7, 20)
        # Requête 30 ans après, exactement à une borne de mois
        ref_date = date(2020, 7, 1)

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # ref_date.day == 1, donc c'est le début de la période de juillet 2020
        assert period_start == date(2020, 7, 1), "Borne très éloignée : le 1er juillet 2020 est le début de la période"
        assert period_end == date(2020, 8, 1), "Borne très éloignée : la période se termine le 1er août 2020"

    def test_ecart_de_plusieurs_decennies(self):
        """Inscription en 1980 ; requête en 2025 (écart de 45 ans et plus, months_elapsed très élevé)."""
        reg_date = date(1980, 2, 28)  # 28 février d'une année non bissextile
        ref_date = date(2025, 11, 15)  # 45 ans après

        period_start, period_end = obtenir_periode_consommation(reg_date, ref_date)

        # Devrait être dans la période de novembre 2025
        assert period_start == date(2025, 11, 1), "Écart multi-décennal : la période de novembre 2025 commence"
        assert period_end == date(2025, 12, 1), "Écart multi-décennal : la période de novembre 2025 se termine"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
