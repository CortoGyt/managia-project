"""Tests unitaires des conversions monétaires en entiers."""

import pytest
from app.utils.monnaie_utils import (
    centimes_vers_micro_euros,
    micro_euros_vers_centimes,
    prix_en_micro_euros,
)


class TestPrixEnMicroEuros:

    def test_sans_marge_le_prix_est_le_cout_converti(self):
        # 2 USD au taux 0,90 = 1,80 EUR
        assert prix_en_micro_euros(2_000_000, 900_000, 0) == 1_800_000

    def test_marge_de_vingt_pour_cent(self):
        # 1 USD au taux 0,90 = 0,90 EUR, majoré de 20 % (2000 points de base) = 1,08 EUR
        assert prix_en_micro_euros(1_000_000, 900_000, 2_000) == 1_080_000

    def test_cout_nul_donne_prix_nul(self):
        assert prix_en_micro_euros(0, 900_000, 5_000) == 0

    def test_le_resultat_est_toujours_un_entier(self):
        assert isinstance(prix_en_micro_euros(333, 913_457, 1_234), int)

    def test_la_somme_des_prix_est_exacte_pour_des_couts_entiers(self):
        couts = [500, 20_000, 1_234_567]
        somme_des_prix = 0
        for cout in couts:
            somme_des_prix += prix_en_micro_euros(cout, 1_000_000, 0)
        assert somme_des_prix == sum(couts)


class TestCentimes:

    def test_centimes_vers_micro_euros(self):
        assert centimes_vers_micro_euros(2_000) == 20_000_000

    @pytest.mark.parametrize("micro_euros, centimes", [(14_999, 1), (15_000, 2), (0, 0)])
    def test_arrondi_au_centime_le_plus_proche(self, micro_euros, centimes):
        assert micro_euros_vers_centimes(micro_euros) == centimes

    def test_aller_retour_exact_sur_les_centimes(self):
        assert micro_euros_vers_centimes(centimes_vers_micro_euros(1_234)) == 1_234
