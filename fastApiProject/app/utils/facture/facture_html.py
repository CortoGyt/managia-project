"""Gabarit HTML des factures, converti en PDF par facture_pdf.generer_pdf.

Fonction pure : aucune base de données, aucun accès réseau ni fichier. TOUT texte venant des
données est échappé : un nom ou une description contenant du HTML s'affiche tel quel dans le
PDF et n'est jamais interprété.

Les montants sont des entiers en centimes ; seul l'affichage les met en forme.
"""

from datetime import date
from html import escape

from app.utils.facture.facture_calculs import (
    formater_euros,
    formater_quantite,
    formater_taux_tva,
)

# À incrémenter à chaque modification visible du gabarit : stocké avec chaque PDF archivé
GABARIT_VERSION = 1

ESPACE_INSECABLE = "\u00a0"

LIBELLES_CATEGORIE = {
    "livraison_biens": "Livraison de biens",
    "prestation_services": "Prestation de services",
    "mixte": "Livraison de biens et prestation de services",
}
TITRES_DOCUMENT = {"facture": "Facture", "avoir": "Avoir"}

STYLE = """
@page {
    size: A4;
    margin: 13mm 15mm 22mm 15mm;
    @bottom-left { content: element(pied); width: 78%; vertical-align: top; }
    @bottom-right {
        content: "Page " counter(page) " / " counter(pages);
        width: 22%; vertical-align: top; text-align: right; white-space: nowrap;
        font-size: 8pt; color: #555;
    }
}
body { font-family: "DejaVu Sans", "Liberation Sans", Arial, sans-serif; font-size: 9pt; color: #111; line-height: 1.35; }
#pied { position: running(pied); font-size: 7pt; color: #555; text-align: left; }
.filigrane {
    position: fixed; top: 40%; left: 0; right: 0; text-align: center;
    font-size: 84pt; font-weight: bold; color: rgba(0, 0, 0, 0.07);
    transform: rotate(-30deg); letter-spacing: 4pt; z-index: -1;
}
.entete { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 6mm; }
.entete .emetteur-nom { font-size: 14pt; font-weight: bold; }
.entete .titre { text-align: right; }
.entete .titre .type { font-size: 22pt; font-weight: bold; text-transform: uppercase; }
.entete .titre .numero { font-size: 11pt; font-weight: bold; margin-top: 1mm; }
.dates { width: 100%; border-collapse: collapse; margin-bottom: 5mm; }
.dates td { border: 0.4pt solid #999; padding: 2mm 3mm; width: 25%; vertical-align: top; }
.dates .libelle { display: block; font-size: 7pt; text-transform: uppercase; color: #555; }
.parties { display: flex; gap: 8mm; margin-bottom: 5mm; }
.partie { flex: 1; border: 0.4pt solid #999; padding: 3mm 4mm; }
.partie h2 { margin: 0 0 2mm 0; font-size: 8pt; text-transform: uppercase; color: #555; }
.partie .nom { font-weight: bold; font-size: 10pt; }
.partie p { margin: 0.6mm 0; }
table.lignes { width: 100%; border-collapse: collapse; margin-bottom: 4mm; }
table.lignes thead { display: table-header-group; }
table.lignes th { background: #eee; border-bottom: 0.8pt solid #444; padding: 2mm 2mm; font-size: 8pt; text-align: left; }
table.lignes td { border-bottom: 0.3pt solid #bbb; padding: 2mm 2mm; vertical-align: top; }
table.lignes tr { break-inside: avoid; }
.droite { text-align: right; white-space: nowrap; }
.totaux { width: 62%; margin-left: 38%; border-collapse: collapse; break-inside: avoid; margin-bottom: 4mm; }
.totaux td { padding: 1.4mm 2mm; border-bottom: 0.3pt solid #ccc; }
.totaux tr.ttc td { font-size: 11pt; font-weight: bold; border-top: 0.8pt solid #444; border-bottom: 0.8pt solid #444; }
.paiement { border: 0.4pt solid #999; padding: 3mm 4mm; break-inside: avoid; }
.paiement h2 { margin: 0 0 2mm 0; font-size: 8pt; text-transform: uppercase; color: #555; }
.paiement p { margin: 0.8mm 0; }
.mention { margin-top: 3mm; font-size: 8pt; }
"""


def _e(valeur) -> str:
    """Échappe un texte pour l'insérer dans le HTML. None devient une chaîne vide."""
    if valeur is None:
        return ""
    return escape(str(valeur), quote=True)


def _montant(cents) -> str:
    return _e(formater_euros(cents).replace(" ", ESPACE_INSECABLE))


def _date_fr(texte_iso) -> str:
    """AAAA-MM-JJ devient JJ/MM/AAAA. Une valeur absente ou invalide est rendue telle quelle."""
    if not texte_iso:
        return "Non renseignée"
    try:
        return date.fromisoformat(texte_iso).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return _e(texte_iso)


def _grouper(chiffres: str, tailles: tuple) -> str:
    """Espace les chiffres par groupes : SIREN (3-3-3), SIRET (3-3-3-5)."""
    if not chiffres or len(chiffres) != sum(tailles):
        return _e(chiffres)
    morceaux = []
    debut = 0
    for taille in tailles:
        morceaux.append(chiffres[debut:debut + taille])
        debut += taille
    return _e(ESPACE_INSECABLE.join(morceaux))


def _ligne_texte(contenu: str) -> str:
    return f"<p>{contenu}</p>"


def _bloc_partie(titre: str, organisme: dict, avec_activite: bool) -> str:
    lignes = [f"<h2>{_e(titre)}</h2>", f'<p class="nom">{_e(organisme.get("nom"))}</p>']

    forme = organisme.get("forme_juridique")
    capital = organisme.get("capital_social_cents")
    rcs = organisme.get("ville_rcs")
    if forme:
        texte = _e(forme)
        if capital is not None:
            texte += f" au capital de {_montant(capital)}"
        if rcs:
            texte += f" - RCS {_e(rcs)}"
        lignes.append(_ligne_texte(texte))

    lignes.append(_ligne_texte(_e(organisme.get("adresse"))))
    lignes.append(_ligne_texte(f'{_e(organisme.get("code_postal"))} {_e(organisme.get("ville"))}'))
    pays = organisme.get("pays")
    if pays and pays != "FR":
        lignes.append(_ligne_texte(_e(pays)))

    if organisme.get("siren"):
        lignes.append(_ligne_texte(f'SIREN : {_grouper(organisme["siren"], (3, 3, 3))}'))
    if organisme.get("siret"):
        lignes.append(_ligne_texte(f'SIRET : {_grouper(organisme["siret"], (3, 3, 3, 5))}'))
    if organisme.get("tva_intracom"):
        lignes.append(_ligne_texte(f'TVA intracommunautaire : {_e(organisme["tva_intracom"])}'))
    if avec_activite and organisme.get("numero_declaration_activite"):
        lignes.append(_ligne_texte(f'N° de déclaration d\'activité : {_e(organisme["numero_declaration_activite"])}'))
    if organisme.get("contact"):
        lignes.append(_ligne_texte(_e(organisme["contact"])))

    return '<div class="partie">' + "".join(lignes) + "</div>"


def _tableau_lignes(facture: dict) -> str:
    sortie = [
        '<table class="lignes"><thead><tr>',
        "<th>Description</th>",
        '<th class="droite">Qté</th>',
        '<th class="droite">Prix unitaire HT</th>',
        '<th class="droite">TVA</th>',
        '<th class="droite">Total HT</th>',
        "</tr></thead><tbody>",
    ]
    for ligne in facture.get("lignes") or []:
        sortie.append(
            "<tr>"
            f'<td>{_e(ligne.get("description"))}</td>'
            f'<td class="droite">{_e(formater_quantite(ligne.get("quantite_centiemes", 0)))}</td>'
            f'<td class="droite">{_montant(ligne.get("prix_unitaire_ht_cents", 0))}</td>'
            f'<td class="droite">{_e(formater_taux_tva(ligne.get("taux_tva_bp", 0)).replace(" ", ESPACE_INSECABLE))}</td>'
            f'<td class="droite">{_montant(ligne.get("total_ht_cents", 0))}</td>'
            "</tr>"
        )
    sortie.append("</tbody></table>")
    return "".join(sortie)


def _tableau_totaux(facture: dict) -> str:
    sortie = [
        '<table class="totaux">',
        f'<tr><td>Total HT</td><td class="droite">{_montant(facture.get("total_ht_cents", 0))}</td></tr>',
    ]
    for detail in facture.get("detail_tva") or []:
        taux = formater_taux_tva(detail.get("taux_bp", 0)).replace(" ", ESPACE_INSECABLE)
        sortie.append(
            f"<tr><td>TVA {_e(taux)} sur {_montant(detail.get('base_ht_cents', 0))}</td>"
            f'<td class="droite">{_montant(detail.get("montant_tva_cents", 0))}</td></tr>'
        )
    sortie.append(
        f'<tr><td>Total TVA</td><td class="droite">{_montant(facture.get("total_tva_cents", 0))}</td></tr>'
    )
    sortie.append(
        f'<tr class="ttc"><td>Total TTC</td><td class="droite">{_montant(facture.get("total_ttc_cents", 0))}</td></tr>'
    )
    sortie.append("</table>")
    return "".join(sortie)


def _bloc_paiement(facture: dict, emetteur: dict) -> str:
    lignes = ["<h2>Conditions de règlement</h2>"]

    if facture.get("conditions_paiement"):
        lignes.append(_ligne_texte(f'Conditions de paiement : {_e(facture["conditions_paiement"])}'))
    lignes.append(_ligne_texte(f'Date limite de paiement : {_date_fr(facture.get("date_echeance"))}'))

    if facture.get("taux_penalites_retard_bp") is not None:
        taux = formater_taux_tva(facture["taux_penalites_retard_bp"]).replace(" ", ESPACE_INSECABLE)
        lignes.append(_ligne_texte(f"Taux des pénalités de retard applicable : {_e(taux)}"))
    if facture.get("indemnite_recouvrement_cents") is not None:
        lignes.append(_ligne_texte(
            "Indemnité forfaitaire pour frais de recouvrement en cas de retard de paiement : "
            f'{_montant(facture["indemnite_recouvrement_cents"])}'
        ))
    lignes.append(_ligne_texte("Pas d'escompte pour paiement anticipé."))

    if emetteur.get("iban"):
        reglement = f'Règlement par virement : IBAN {_e(emetteur["iban"])}'
        if emetteur.get("bic"):
            reglement += f' - BIC {_e(emetteur["bic"])}'
        lignes.append(_ligne_texte(reglement))

    if facture.get("mention_tva"):
        lignes.append(f'<p class="mention">{_e(facture["mention_tva"])}</p>')
    if facture.get("tva_sur_les_debits"):
        lignes.append(
            '<p class="mention">Option pour le paiement de la taxe d\'après les débits.</p>'
        )
    return '<div class="paiement">' + "".join(lignes) + "</div>"


def _ligne_legale(emetteur: dict, brouillon: bool) -> str:
    """Pied de page : identité légale de l'émetteur, ou avertissement pour un brouillon."""
    if brouillon:
        return "Brouillon : ce document n'a aucune valeur légale tant que la facture n'est pas émise."
    elements = [_e(emetteur.get("nom"))]
    if emetteur.get("forme_juridique"):
        texte = _e(emetteur["forme_juridique"])
        if emetteur.get("capital_social_cents") is not None:
            texte += f' au capital de {_montant(emetteur["capital_social_cents"])}'
        elements.append(texte)
    if emetteur.get("siren"):
        elements.append(f'SIREN {_grouper(emetteur["siren"], (3, 3, 3))}')
    if emetteur.get("ville_rcs"):
        elements.append(f'RCS {_e(emetteur["ville_rcs"])}')
    if emetteur.get("tva_intracom"):
        elements.append(f'TVA {_e(emetteur["tva_intracom"])}')
    return " - ".join(elements)


def construire_html_facture(facture: dict, emetteur: dict, client: dict) -> str:
    """Construit le HTML complet d'une facture, d'un avoir ou d'un brouillon.

    emetteur et client : les snapshots figés pour une facture émise, ou les organismes
    actuels pour un brouillon. Les deux ont les mêmes noms de champs.
    """
    brouillon = facture.get("statut") == "brouillon"
    titre = TITRES_DOCUMENT.get(facture.get("type"), "Facture")

    if brouillon:
        bloc_numero = '<div class="numero">Non numéroté</div>'
    else:
        bloc_numero = f'<div class="numero">N° {_e(facture.get("numero"))}</div>'

    categorie = LIBELLES_CATEGORIE.get(facture.get("categorie_operation"), "")
    if brouillon:
        date_emission = "À l'émission"
    else:
        date_emission = _date_fr(facture.get("date_emission"))
    dates = (
        '<table class="dates"><tr>'
        f'<td><span class="libelle">Date d\'émission</span>{date_emission}</td>'
        f'<td><span class="libelle">Date de prestation</span>{_date_fr(facture.get("date_prestation"))}</td>'
        f'<td><span class="libelle">Date d\'échéance</span>{_date_fr(facture.get("date_echeance"))}</td>'
        f'<td><span class="libelle">Nature de l\'opération</span>{_e(categorie)}</td>'
        "</tr></table>"
    )

    livraison = ""
    if facture.get("adresse_livraison"):
        livraison = (
            '<p class="mention"><strong>Adresse de livraison :</strong> '
            f'{_e(facture["adresse_livraison"])}</p>'
        )

    morceaux = [
        "<!DOCTYPE html>",
        '<html lang="fr"><head><meta charset="utf-8">',
        f"<title>{_e(titre)} {_e(facture.get('numero') or '')}</title>",
        f"<style>{STYLE}</style></head><body>",
        f'<div id="pied">{_ligne_legale(emetteur, brouillon)}</div>',
    ]
    if brouillon:
        morceaux.append('<div class="filigrane">BROUILLON</div>')
    morceaux.extend([
        '<div class="entete">',
        f'<div class="emetteur-nom">{_e(emetteur.get("nom"))}</div>',
        f'<div class="titre"><div class="type">{_e(titre)}</div>{bloc_numero}</div>',
        "</div>",
        dates,
        '<div class="parties">',
        _bloc_partie("Émetteur", emetteur, avec_activite=True),
        _bloc_partie("Client", client, avec_activite=False),
        "</div>",
        livraison,
        _tableau_lignes(facture),
        _tableau_totaux(facture),
        _bloc_paiement(facture, emetteur),
        "</body></html>",
    ])
    return "".join(morceaux)
