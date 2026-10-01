"""Calculs de montants de facture.

Conventions :
- les montants sont des entiers en centimes (suffixe _cents) ;
- les quantités sont des entiers en centièmes (suffixe _centiemes : 50 = 0,5) ;
- les taux de TVA sont des entiers en points de base (2000 = 20 %) ;
- aucun float dans les calculs. Decimal n'est utilisé qu'à l'entrée,
  pour convertir la quantité reçue de l'API en centièmes.
"""

from decimal import Decimal

TAUX_TVA_MAX_BP = 10000


def diviser_arrondi(numerateur: int, diviseur: int) -> int:
    """Division entière arrondie au plus proche, moitié vers le haut.

    Valable pour un numérateur >= 0 (les avoirs sont des documents distincts
    à montants positifs, donc aucun montant négatif n'est calculé ici).
    """
    if numerateur < 0:
        raise ValueError("Le numérateur ne peut pas être négatif")
    if diviseur <= 0:
        raise ValueError("Le diviseur doit être strictement positif")
    return (numerateur * 2 + diviseur) // (diviseur * 2)


def quantite_vers_centiemes(quantite: Decimal) -> int:
    """Convertit une quantité décimale (max 2 décimales) en centièmes entiers."""
    if not isinstance(quantite, Decimal):
        raise TypeError("La quantité doit être un Decimal")
    centiemes = quantite * 100
    if centiemes != centiemes.to_integral_value():
        raise ValueError("La quantité ne peut pas avoir plus de 2 décimales")
    return int(centiemes)


def calculer_ligne(ligne: dict) -> dict:
    """Retourne une copie de la ligne avec total_ht_cents calculé."""
    prix = ligne["prix_unitaire_ht_cents"]
    quantite = ligne["quantite_centiemes"]
    taux = ligne["taux_tva_bp"]

    if prix < 0:
        raise ValueError("Le prix unitaire ne peut pas être négatif")
    if quantite <= 0:
        raise ValueError("La quantité doit être strictement positive")
    if taux < 0 or taux > TAUX_TVA_MAX_BP:
        raise ValueError("Le taux de TVA doit être compris entre 0 et 10000 points de base")

    resultat = dict(ligne)
    resultat["total_ht_cents"] = diviser_arrondi(prix * quantite, 100)
    return resultat


def calculer_totaux(lignes: list) -> dict:
    """Calcule les totaux à partir de lignes dont total_ht_cents est déjà calculé.

    La TVA est calculée par taux, sur la somme des bases HT de ce taux,
    et arrondie une seule fois par taux.
    """
    total_ht = 0
    bases_par_taux = {}
    for ligne in lignes:
        total_ht += ligne["total_ht_cents"]
        taux = ligne["taux_tva_bp"]
        if taux not in bases_par_taux:
            bases_par_taux[taux] = 0
        bases_par_taux[taux] += ligne["total_ht_cents"]

    detail_tva = []
    total_tva = 0
    for taux in sorted(bases_par_taux.keys()):
        base = bases_par_taux[taux]
        montant = diviser_arrondi(base * taux, 10000)
        detail_tva.append({
            "taux_bp": taux,
            "base_ht_cents": base,
            "montant_tva_cents": montant,
        })
        total_tva += montant

    return {
        "total_ht_cents": total_ht,
        "detail_tva": detail_tva,
        "total_tva_cents": total_tva,
        "total_ttc_cents": total_ht + total_tva,
    }


def calculer_facture(lignes: list) -> dict:
    """Calcule les lignes puis les totaux. Point d'entrée unique pour le service."""
    lignes_calculees = []
    for ligne in lignes:
        lignes_calculees.append(calculer_ligne(ligne))

    resultat = calculer_totaux(lignes_calculees)
    resultat["lignes"] = lignes_calculees
    return resultat


def formater_euros(cents: int) -> str:
    """Affichage uniquement : 123456 -> '1 234,56 €'."""
    if cents < 0:
        raise ValueError("Montant négatif non supporté à l'affichage")
    euros, reste = divmod(cents, 100)
    euros_texte = f"{euros:,}".replace(",", " ")
    return f"{euros_texte},{reste:02d} €"


def formater_quantite(centiemes: int) -> str:
    """Affichage uniquement : 50 -> '0,5', 105 -> '1,05', 200 -> '2'."""
    entier, reste = divmod(centiemes, 100)
    if reste == 0:
        return str(entier)
    texte = f"{entier},{reste:02d}"
    return texte.rstrip("0")


def formater_taux_tva(taux_bp: int) -> str:
    """Affichage uniquement : 2000 -> '20 %', 550 -> '5,5 %', 0 -> '0 %'."""
    entier, reste = divmod(taux_bp, 100)
    if reste == 0:
        return f"{entier} %"
    texte = f"{entier},{reste:02d}".rstrip("0")
    return f"{texte} %"
