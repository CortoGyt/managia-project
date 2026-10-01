"""Conversion du HTML d'une facture en PDF (WeasyPrint).

Le HTML est construit par facture_html.construire_html_facture, qui échappe tout texte des
données. Par sécurité supplémentaire, WeasyPrint n'a le droit de charger AUCUNE ressource
externe (image, feuille de style, police distante ou locale) : une facture ne doit jamais
déclencher de requête réseau ni lire un fichier du serveur.
"""

import threading

from weasyprint import HTML

# Les endpoints FastAPI synchrones s'exécutent dans un pool de threads : plusieurs PDF peuvent être
# demandés en même temps. La génération s'effectue donc une à la fois, car WeasyPrint s'appuie
# sur des bibliothèques système (Pango, fontconfig) dont on ne veut pas dépendre pour la
# concurrence. Une facture se génère en une fraction de seconde : le coût est négligeable.
_VERROU_GENERATION = threading.Lock()


def refuser_les_ressources(url, *arguments, **options):
    """Récupérateur d'URL qui interdit tout chargement de ressource."""
    raise ValueError(f"Ressource externe interdite dans une facture : {url}")


def generer_pdf(html: str) -> bytes:
    """Convertit un document HTML en PDF et renvoie les octets du fichier."""
    with _VERROU_GENERATION:
        return HTML(string=html, url_fetcher=refuser_les_ressources).write_pdf()
