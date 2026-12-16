"""Tests des calculs de facture : division arrondie, quantités en centièmes, lignes, totaux par taux
de TVA et formatage des montants."""

from decimal import Decimal

import pytest
from app.utils.facture.facture_calculs import (
    calculer_facture,
    calculer_ligne,
    calculer_totaux,
    diviser_arrondi,
    formater_euros,
    formater_quantite,
    formater_taux_tva,
    quantite_vers_centiemes,
)


def creer_ligne(prix_cents, quantite_centiemes, taux_bp=2000, description="Formation"):
    return {
        "description": description,
        "prix_unitaire_ht_cents": prix_cents,
        "quantite_centiemes": quantite_centiemes,
        "taux_tva_bp": taux_bp,
    }


# ---------- diviser_arrondi ----------

@pytest.mark.parametrize(
    "numerateur, diviseur, attendu",
    [
        (0, 5, 0),
        (4, 10, 0),
        (5, 10, 1),   # moitié vers le haut
        (14, 10, 1),
        (15, 10, 2),  # moitié vers le haut
        (100, 100, 1),
        (11994000, 10000, 1199),
    ],
)
def test_diviser_arrondi(numerateur, diviseur, attendu):
    assert diviser_arrondi(numerateur, diviseur) == attendu


def test_diviser_arrondi_refuse_numerateur_negatif():
    with pytest.raises(ValueError) as erreur:
        diviser_arrondi(-1, 10)
    assert str(erreur.value) == "Le numérateur ne peut pas être négatif"


def test_diviser_arrondi_refuse_diviseur_nul():
    with pytest.raises(ValueError) as erreur:
        diviser_arrondi(10, 0)
    assert str(erreur.value) == "Le diviseur doit être strictement positif"


# ---------- quantite_vers_centiemes ----------

@pytest.mark.parametrize(
    "quantite, attendu",
    [
        (Decimal(1), 100),
        (Decimal("0.5"), 50),
        (Decimal("2.25"), 225),
        (Decimal("0.01"), 1),
    ],
)
def test_quantite_vers_centiemes(quantite, attendu):
    assert quantite_vers_centiemes(quantite) == attendu


def test_quantite_vers_centiemes_refuse_trois_decimales():
    with pytest.raises(ValueError) as erreur:
        quantite_vers_centiemes(Decimal("1.005"))
    assert str(erreur.value) == "La quantité ne peut pas avoir plus de 2 décimales"


def test_quantite_vers_centiemes_refuse_un_float():
    with pytest.raises(TypeError) as erreur:
        quantite_vers_centiemes(0.5)
    assert str(erreur.value) == "La quantité doit être un Decimal"


# ---------- calculer_ligne ----------


def test_ligne_trois_fois_0_10_sans_erreur_de_flottant():
    ligne = calculer_ligne(creer_ligne(10, 300))
    assert ligne["total_ht_cents"] == 30


def test_ligne_demi_journee():
    ligne = calculer_ligne(creer_ligne(100000, 50))
    assert ligne["total_ht_cents"] == 50000


def test_ligne_arrondi_au_centime():
    # 0,01 EUR x 0,5 = 0,005 EUR -> arrondi à 0,01 EUR (moitié vers le haut)
    ligne = calculer_ligne(creer_ligne(1, 50))
    assert ligne["total_ht_cents"] == 1


def test_ligne_prix_zero_autorise():
    ligne = calculer_ligne(creer_ligne(0, 100))
    assert ligne["total_ht_cents"] == 0


def test_ligne_ne_modifie_pas_l_entree():
    entree = creer_ligne(1999, 300)
    calculer_ligne(entree)
    assert "total_ht_cents" not in entree


def test_ligne_refuse_prix_negatif():
    with pytest.raises(ValueError) as erreur:
        calculer_ligne(creer_ligne(-1, 100))
    assert str(erreur.value) == "Le prix unitaire ne peut pas être négatif"


def test_ligne_refuse_quantite_nulle():
    with pytest.raises(ValueError) as erreur:
        calculer_ligne(creer_ligne(100, 0))
    assert str(erreur.value) == "La quantité doit être strictement positive"


@pytest.mark.parametrize("taux_bp", [10001, -1])
def test_ligne_refuse_taux_hors_bornes(taux_bp):
    with pytest.raises(ValueError) as erreur:
        calculer_ligne(creer_ligne(100, 100, taux_bp=taux_bp))
    assert str(erreur.value) == "Le taux de TVA doit être compris entre 0 et 10000 points de base"


# ---------- calculer_totaux / calculer_facture ----------

def test_totaux_un_taux():
    resultat = calculer_facture([creer_ligne(1999, 300)])
    assert resultat["total_ht_cents"] == 5997
    assert resultat["total_tva_cents"] == 1199
    assert resultat["total_ttc_cents"] == 7196
    assert resultat["detail_tva"] == [
        {"taux_bp": 2000, "base_ht_cents": 5997, "montant_tva_cents": 1199}
    ]


def test_totaux_plusieurs_taux():
    resultat = calculer_facture([
        creer_ligne(1000, 100, taux_bp=2000),
        creer_ligne(1000, 100, taux_bp=550),
        creer_ligne(500, 100, taux_bp=0),
    ])
    assert resultat["total_ht_cents"] == 2500
    # 1000 x 20 % = 200 ; 1000 x 5,5 % = 55 ; 500 x 0 % = 0
    assert resultat["total_tva_cents"] == 255
    assert resultat["total_ttc_cents"] == 2755
    assert resultat["detail_tva"] == [
        {"taux_bp": 0, "base_ht_cents": 500, "montant_tva_cents": 0},
        {"taux_bp": 550, "base_ht_cents": 1000, "montant_tva_cents": 55},
        {"taux_bp": 2000, "base_ht_cents": 1000, "montant_tva_cents": 200},
    ]


def test_tva_arrondie_par_taux_et_non_par_ligne():
    # 3 lignes de 3,33 EUR à 20 % :
    # TVA ligne par ligne : 3 x round(0,666) = 3 x 0,67 = 2,01
    # TVA sur la base du taux : round(9,99 x 0,2) = round(1,998) = 2,00
    lignes = [creer_ligne(333, 100), creer_ligne(333, 100), creer_ligne(333, 100)]
    resultat = calculer_facture(lignes)
    assert resultat["total_ht_cents"] == 999
    assert resultat["total_tva_cents"] == 200


def test_totaux_liste_vide():
    resultat = calculer_totaux([])
    assert resultat == {
        "total_ht_cents": 0,
        "detail_tva": [],
        "total_tva_cents": 0,
        "total_ttc_cents": 0,
    }


def test_totaux_ttc_est_toujours_ht_plus_tva():
    # Balayage de prix et quantités : la cohérence interne ne doit jamais casser.
    for prix in (1, 7, 99, 333, 1999, 123457):
        for quantite in (1, 33, 50, 100, 250, 1001):
            for taux in (0, 550, 1000, 2000):
                resultat = calculer_facture([creer_ligne(prix, quantite, taux_bp=taux)])
                assert resultat["total_ttc_cents"] == (
                    resultat["total_ht_cents"] + resultat["total_tva_cents"]
                )


# ---------- formatage ----------

@pytest.mark.parametrize(
    "cents, attendu",
    [
        (0, "0,00 €"),
        (5, "0,05 €"),
        (1250, "12,50 €"),
        (123456, "1 234,56 €"),
        (100000000, "1 000 000,00 €"),
    ],
)
def test_formater_euros(cents, attendu):
    assert formater_euros(cents) == attendu


def test_formater_euros_refuse_negatif():
    with pytest.raises(ValueError) as erreur:
        formater_euros(-1)
    assert str(erreur.value) == "Montant négatif non supporté à l'affichage"


@pytest.mark.parametrize(
    "centiemes, attendu",
    [
        (100, "1"),
        (200, "2"),
        (50, "0,5"),
        (105, "1,05"),
        (250, "2,5"),
        (1000, "10"),
        (1, "0,01"),
    ],
)
def test_formater_quantite(centiemes, attendu):
    assert formater_quantite(centiemes) == attendu


@pytest.mark.parametrize(
    "taux_bp, attendu",
    [(2000, "20 %"), (550, "5,5 %"), (0, "0 %"), (210, "2,1 %"), (1000, "10 %")],
)
def test_formater_taux_tva(taux_bp, attendu):
    assert formater_taux_tva(taux_bp) == attendu
