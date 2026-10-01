"""Tests du PDF généré. Ils sont ignorés (et non en échec) si WeasyPrint n'a pas ses bibliothèques
système, ou si pypdf, qui sert à relire le texte du PDF, n'est pas installé."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from app.utils.facture.facture_calculs import calculer_facture
from app.utils.facture.facture_html import construire_html_facture

try:
    from app.utils.facture.facture_pdf import generer_pdf, refuser_les_ressources
except (ImportError, OSError):
    generer_pdf = None
    refuser_les_ressources = None

try:
    from io import BytesIO

    from pypdf import PdfReader
except ImportError:
    PdfReader = None

pytestmark = pytest.mark.skipif(
    generer_pdf is None, reason="WeasyPrint indisponible (bibliothèques système manquantes)"
)
necessite_pypdf = pytest.mark.skipif(PdfReader is None, reason="pypdf non installé")


def emetteur_complet():
    return {
        "organism_id": "aaaaaaaaaaaaaaaaaaaaaaaa",
        "nom": "École Émettrice",
        "adresse": "12 rue des Écoles",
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
    }


def client_complet():
    return {
        "organism_id": "bbbbbbbbbbbbbbbbbbbbbbbb",
        "nom": "Centre Client",
        "adresse": "2 avenue du Port",
        "code_postal": "44000",
        "ville": "Nantes",
        "contact": "compta@centre.test",
        "siren": "552032534",
        "pays": "FR",
    }


def facture(nombre_de_lignes=3, statut="emise", description="Formation Python avancée"):
    lignes = []
    for indice in range(nombre_de_lignes):
        lignes.append({
            "description": f"{description} - module {indice + 1}",
            "quantite_centiemes": 150 + indice,
            "prix_unitaire_ht_cents": 45000 + indice * 100,
            "taux_tva_bp": 2000,
        })
    document = {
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
    document.update(calculer_facture(lignes))
    return document


def pdf_de(document):
    return generer_pdf(construire_html_facture(document, emetteur_complet(), client_complet()))


def sans_espaces(texte):
    """L'extraction de texte du PDF peut couper un mot (« T otal ») à cause du crénage : pour les
    libellés courts, on compare sans aucune espace."""
    return "".join(texte.split())


def pages_du_pdf(octets):
    """Texte de chaque page, espaces normalisés (les espaces insécables deviennent des espaces)."""
    lecteur = PdfReader(BytesIO(octets))
    pages = []
    for page in lecteur.pages:
        pages.append(" ".join(page.extract_text().split()))
    return pages


# ---------- le fichier ----------

def test_le_resultat_est_un_pdf():
    octets = pdf_de(facture())
    assert isinstance(octets, bytes)
    assert octets.startswith(b"%PDF")
    assert len(octets) > 1000


# ---------- contenu ----------

@necessite_pypdf
def test_le_texte_du_pdf_contient_les_informations_essentielles():
    texte = " ".join(pages_du_pdf(pdf_de(facture())))

    assert "F-2026-014" in texte
    assert "École Émettrice" in texte
    assert "Centre Client" in texte
    assert "443 061 841" in texte
    assert "TotalTTC" in sans_espaces(texte)
    assert "€" in texte
    assert "Datelimitedepaiement:31/10/2026" in sans_espaces(texte)
    assert "Pas d'escompte pour paiement anticipé" in texte
    assert "FR7630006000011234567890189" in texte


@necessite_pypdf
def test_accents_et_symbole_euro_sont_rendus():
    texte = " ".join(pages_du_pdf(pdf_de(facture())))
    for attendu in ("École", "Émettrice", "avancée", "règlement", "pénalités", "d'échéance", "€"):
        assert attendu in texte or attendu.lower() in texte.lower()


@necessite_pypdf
def test_une_facture_courte_tient_sur_une_page():
    pages = pages_du_pdf(pdf_de(facture(3)))
    assert len(pages) == 1
    assert "Page 1 / 1" in pages[0]


@necessite_pypdf
def test_un_brouillon_porte_le_filigrane_et_aucun_numero():
    texte = " ".join(pages_du_pdf(pdf_de(facture(3, "brouillon"))))
    assert "BROUILLON" in texte
    assert "F-2026" not in texte
    assert "aucune valeur légale" in texte


@necessite_pypdf
def test_une_facture_emise_n_a_pas_de_filigrane():
    texte = " ".join(pages_du_pdf(pdf_de(facture(3))))
    assert "BROUILLON" not in texte


# ---------- pagination ----------

@necessite_pypdf
def test_une_facture_longue_est_paginee_avec_en_tete_repete_et_totaux_groupes():
    pages = pages_du_pdf(pdf_de(facture(60)))

    assert len(pages) >= 2
    for numero, texte in enumerate(pages, start=1):
        assert "Description" in texte, f"en-tête du tableau absent de la page {numero}"
        assert f"Page {numero} / {len(pages)}" in texte

    pages_avec_total = []
    for numero, texte in enumerate(pages, start=1):
        if "TotalTTC" in sans_espaces(texte):
            pages_avec_total.append(numero)
    assert pages_avec_total == [len(pages)]

    derniere = sans_espaces(pages[-1])
    assert "TotalHT" in derniere
    assert "TotalTVA" in derniere
    assert "CONDITIONSDERÈGLEMENT" in derniere.upper()


@necessite_pypdf
def test_toutes_les_lignes_sont_presentes_apres_pagination():
    texte = " ".join(pages_du_pdf(pdf_de(facture(60))))
    for numero in (1, 30, 60):
        assert f"module {numero}" in texte


@necessite_pypdf
def test_une_description_longue_n_est_pas_tronquee():
    longue = "Accompagnement pédagogique personnalisé " * 5
    document = facture(1, description=longue.strip())
    texte = " ".join(pages_du_pdf(pdf_de(document)))
    assert "Accompagnement pédagogique personnalisé" in texte
    assert texte.count("Accompagnement pédagogique personnalisé") >= 5


# ---------- sécurité ----------

@necessite_pypdf
def test_le_html_dans_les_donnees_s_affiche_tel_quel():
    document = facture(1)
    document["lignes"][0]["description"] = "<script>alert(1)</script> & <b>gras</b>"
    texte = " ".join(pages_du_pdf(pdf_de(document)))
    assert "<script>alert(1)</script>" in texte
    assert "<b>gras</b>" in texte


def test_les_ressources_externes_sont_refusees():
    with pytest.raises(ValueError):
        refuser_les_ressources("http://exemple.test/image.png")
    with pytest.raises(ValueError):
        refuser_les_ressources("file:///etc/passwd")


def test_une_ressource_externe_dans_le_html_ne_bloque_pas_la_generation():
    # Le récupérateur refuse l'URL : WeasyPrint ignore l'image et produit quand même le PDF.
    html_hostile = '<html><body><p>Facture</p><img src="http://127.0.0.1:9/x.png"></body></html>'
    octets = generer_pdf(html_hostile)
    assert octets.startswith(b"%PDF")


def test_plusieurs_pdf_demandes_en_meme_temps_sont_tous_valides():
    """Les endpoints synchrones tournent dans un pool de threads : la génération doit tenir."""
    documents = []
    for numero in range(6):
        documents.append(facture(3 + numero))

    with ThreadPoolExecutor(max_workers=6) as executeur:
        futurs = []
        for document in documents:
            futurs.append(executeur.submit(pdf_de, document))
        resultats = []
        for futur in futurs:
            resultats.append(futur.result())

    assert len(resultats) == 6
    for octets in resultats:
        assert octets.startswith(b"%PDF")
        assert len(octets) > 1000
