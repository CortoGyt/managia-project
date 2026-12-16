"""Tests du rendu HTML des factures : numéro et filigrane, titre, échappement, formats français,
mentions légales, identités de l'émetteur et du client."""

import pytest
from app.utils.facture.facture_calculs import calculer_facture
from app.utils.facture.facture_html import (
    ESPACE_INSECABLE,
    construire_html_facture,
)


def emetteur_complet(**surcharges):
    organisme = {
        "organism_id": "aaaaaaaaaaaaaaaaaaaaaaaa",
        "nom": "Ecole Emettrice",
        "adresse": "12 rue des Ecoles",
        "code_postal": "35000",
        "ville": "Rennes",
        "contact": "facturation@ecole.test",
        "siren": "443061841",
        "siret": "44306184100047",
        "tva_intracom": "FR00443061841",
        "forme_juridique": "SAS",
        "capital_social_cents": 1000000,
        "ville_rcs": "Rennes",
        "pays": "FR",
        "iban": "FR7630006000011234567890189",
        "bic": "AGRIFRPP",
        "numero_declaration_activite": "53350000000",
    }
    organisme.update(surcharges)
    return organisme


def client_complet(**surcharges):
    organisme = {
        "organism_id": "bbbbbbbbbbbbbbbbbbbbbbbb",
        "nom": "Centre Client",
        "adresse": "2 avenue du Port",
        "code_postal": "44000",
        "ville": "Nantes",
        "contact": "compta@centre.test",
        "siren": "552032534",
        "pays": "FR",
    }
    organisme.update(surcharges)
    return organisme


def facture_complete(statut="emise", **surcharges):
    calcul = calculer_facture([
        {"description": "Formation Python", "quantite_centiemes": 300, "prix_unitaire_ht_cents": 1999, "taux_tva_bp": 2000},
    ])
    facture = {
        "type": "facture",
        "statut": statut,
        "numero": "F-2026-014" if statut != "brouillon" else None,
        "date_emission": "2026-10-01" if statut != "brouillon" else None,
        "date_prestation": "2026-09-15",
        "date_echeance": "2026-10-31",
        "categorie_operation": "prestation_services",
        "conditions_paiement": "Paiement à 30 jours",
        "taux_penalites_retard_bp": 1500,
        "indemnite_recouvrement_cents": 4000,
        "mention_tva": None,
        "tva_sur_les_debits": False,
        "adresse_livraison": None,
    }
    facture.update(calcul)
    facture.update(surcharges)
    return facture


def html(facture=None, emetteur=None, client=None):
    return construire_html_facture(
        facture if facture is not None else facture_complete(),
        emetteur if emetteur is not None else emetteur_complet(),
        client if client is not None else client_complet(),
    )


def insecable(texte):
    """Seules les valeurs formatées (montants, taux, numéros groupés) contiennent des espaces
    insécables : on n'applique cette fonction qu'à ces valeurs, jamais à une phrase entière."""
    return texte.replace(" ", ESPACE_INSECABLE)


# ---------- titre, numéro, brouillon ----------

def test_facture_emise_affiche_son_numero_et_pas_de_filigrane():
    document = html()
    assert "N° F-2026-014" in document
    assert '<div class="type">Facture</div>' in document
    assert 'class="filigrane"' not in document
    assert "Non numéroté" not in document


def test_brouillon_n_a_pas_de_numero_et_porte_un_filigrane():
    document = html(facture_complete("brouillon"))
    assert 'class="filigrane">BROUILLON<' in document
    assert "Non numéroté" in document
    assert "F-2026" not in document
    assert "À l'émission" in document
    assert "aucune valeur légale" in document


def test_un_avoir_porte_le_titre_avoir():
    document = html(facture_complete(type="avoir", numero="A-2026-001"))
    assert '<div class="type">Avoir</div>' in document
    assert "N° A-2026-001" in document


def test_type_inconnu_retombe_sur_facture():
    assert '<div class="type">Facture</div>' in html(facture_complete(type="autre"))


# ---------- échappement ----------

def test_le_html_des_donnees_est_echappe():
    emetteur = emetteur_complet(nom='<script>alert("x")</script> & Cie')
    client = client_complet(nom="<b>Client</b>")
    facture = facture_complete(conditions_paiement="<i>30 jours</i>", mention_tva="<u>exonéré</u>")
    facture["lignes"][0]["description"] = '<img src="http://exemple.test/x.png"> Formation'

    document = html(facture, emetteur, client)

    for dangereux in ("<script>", "<b>Client</b>", "<i>30 jours</i>", "<u>exonéré</u>", "<img src="):
        assert dangereux not in document
    assert "&lt;script&gt;" in document
    assert "&amp; Cie" in document
    assert "&lt;img src=&quot;http://exemple.test/x.png&quot;&gt;" in document


def test_aucune_ressource_externe_n_est_referencee():
    document = html()
    for interdit in ("http://", "https://", "<img", "<link", "@import", "url("):
        assert interdit not in document


# ---------- montants et formats ----------

def test_montants_avec_espaces_insecables():
    # 3 x 19,99 EUR = 59,97 EUR HT ; TVA 20 % = 11,99 EUR ; TTC = 71,96 EUR
    document = html()
    assert f'<tr><td>Total HT</td><td class="droite">{insecable("59,97 €")}</td></tr>' in document
    assert (
        f'<tr><td>TVA {insecable("20 %")} sur {insecable("59,97 €")}</td>'
        f'<td class="droite">{insecable("11,99 €")}</td></tr>'
    ) in document
    assert f'<tr><td>Total TVA</td><td class="droite">{insecable("11,99 €")}</td></tr>' in document
    assert f'<tr class="ttc"><td>Total TTC</td><td class="droite">{insecable("71,96 €")}</td></tr>' in document


def test_grand_montant_avec_separateur_de_milliers_insecable():
    calcul = calculer_facture([
        {"description": "Gros contrat", "quantite_centiemes": 100, "prix_unitaire_ht_cents": 123456789, "taux_tva_bp": 2000},
    ])
    document = html(facture_complete(**calcul))
    assert insecable("1 234 567,89 €") in document


def test_dates_au_format_francais():
    document = html()
    assert "01/10/2026" in document
    assert "15/09/2026" in document
    assert "31/10/2026" in document


def test_une_date_invalide_n_empeche_pas_la_generation():
    document = html(facture_complete(date_echeance="pas une date"))
    assert "pas une date" in document


def test_quantite_et_taux_formates():
    calcul = calculer_facture([
        {"description": "Demi-journée", "quantite_centiemes": 50, "prix_unitaire_ht_cents": 100000, "taux_tva_bp": 550},
    ])
    document = html(facture_complete(**calcul))
    assert ">0,5<" in document
    assert insecable("5,5 %") in document


def test_une_ligne_de_tva_par_taux():
    calcul = calculer_facture([
        {"description": "A", "quantite_centiemes": 100, "prix_unitaire_ht_cents": 10000, "taux_tva_bp": 2000},
        {"description": "B", "quantite_centiemes": 100, "prix_unitaire_ht_cents": 5000, "taux_tva_bp": 0},
    ])
    document = html(facture_complete(**calcul))
    assert f"TVA {insecable('20 %')} sur {insecable('100,00 €')}" in document
    assert f"TVA {insecable('0 %')} sur {insecable('50,00 €')}" in document
    # 100 EUR à 20 % + 50 EUR à 0 % = 170 EUR TTC
    assert f'<tr class="ttc"><td>Total TTC</td><td class="droite">{insecable("170,00 €")}</td></tr>' in document


# ---------- mentions légales ----------

def test_mentions_de_paiement_obligatoires():
    document = html()
    assert "Paiement à 30 jours" in document
    assert "Date limite de paiement : 31/10/2026" in document
    assert f"Taux des pénalités de retard applicable : {insecable('15 %')}" in document
    assert (
        "Indemnité forfaitaire pour frais de recouvrement en cas de retard de paiement : "
        f"{insecable('40,00 €')}"
    ) in document
    assert "Pas d'escompte pour paiement anticipé." in document


@pytest.mark.parametrize(
    "categorie, libelle",
    [
        ("prestation_services", "Prestation de services"),
        ("mixte", "Livraison de biens et prestation de services"),
        ("livraison_biens", "Livraison de biens"),
    ],
)
def test_nature_de_l_operation(categorie, libelle):
    document = html(facture_complete(categorie_operation=categorie))
    assert f"Nature de l'opération</span>{libelle}</td>" in document


def test_mention_de_tva_et_option_sur_les_debits_seulement_si_renseignees():
    assert "exonération" not in html()
    assert "après les débits" not in html()

    document = html(facture_complete(mention_tva="TVA non applicable, art. 261-4-4° du CGI", tva_sur_les_debits=True))
    assert "TVA non applicable, art. 261-4-4° du CGI" in document
    assert "Option pour le paiement de la taxe d'après les débits." in document


def test_adresse_de_livraison_seulement_si_renseignee():
    assert "Adresse de livraison" not in html()
    document = html(facture_complete(adresse_livraison="5 quai du Chargement 29200 Brest"))
    assert "Adresse de livraison" in document
    assert "5 quai du Chargement 29200 Brest" in document


# ---------- parties ----------

def test_identite_de_l_emetteur():
    document = html()
    assert "SAS" in document
    assert f"au capital de {insecable('10 000,00 €')}" in document
    assert "RCS Rennes" in document
    assert f"SIREN : {insecable('443 061 841')}" in document
    assert f"SIRET : {insecable('443 061 841 00047')}" in document
    assert "TVA intracommunautaire : FR00443061841" in document
    assert "N° de déclaration d'activité : 53350000000" in document


def test_identite_du_client():
    document = html()
    assert "Centre Client" in document
    assert f"SIREN : {insecable('552 032 534')}" in document


def test_coordonnees_bancaires_de_l_emetteur_seulement():
    document = html(client=client_complet(iban="FR7630004000031234567890143", bic="BNPAFRPP"))
    assert "IBAN FR7630006000011234567890189" in document
    assert "BIC AGRIFRPP" in document
    assert "FR7630004000031234567890143" not in document
    assert "BNPAFRPP" not in document


def test_le_numero_de_declaration_d_activite_du_client_n_est_pas_affiche():
    document = html(client=client_complet(numero_declaration_activite="99999999999"))
    assert "99999999999" not in document


def test_le_pays_n_est_affiche_que_s_il_n_est_pas_la_france():
    assert ">BE<" not in html()
    assert "<p>BE</p>" in html(client=client_complet(pays="BE"))


def test_pied_de_page_legal_de_l_emetteur():
    document = html()
    assert "Ecole Emettrice - SAS au capital de" in document
    assert f"SIREN {insecable('443 061 841')}" in document
    assert "RCS Rennes" in document
    assert "TVA FR00443061841" in document


# ---------- robustesse ----------

def test_organismes_minimaux_ne_font_pas_planter_la_generation():
    emetteur = {
        "nom": "Emetteur", "adresse": "1 rue", "code_postal": "35000", "ville": "Rennes",
        "contact": "e@e.test", "organism_id": "x",
    }
    client = {
        "nom": "Client", "adresse": "2 rue", "code_postal": "44000", "ville": "Nantes",
        "contact": "c@c.test", "organism_id": "y",
    }
    facture = facture_complete(conditions_paiement=None, taux_penalites_retard_bp=None, indemnite_recouvrement_cents=None)

    document = html(facture, emetteur, client)

    assert "Emetteur" in document
    assert "Client" in document
    assert "IBAN" not in document
    assert "Taux des pénalités" not in document
