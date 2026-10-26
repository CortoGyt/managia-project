"""Remonte en tête de fichier les imports placés dans des fonctions des tests.

Usage, depuis fastApiProject :
    python maj_imports_tests.py 1    (lot 1 : bibliothèque standard, bson, pydantic_core, security)
    python maj_imports_tests.py 2    (lot 2 : modules de l'application)

Tout ou rien : ABANDON si un import attendu n'est pas trouvé le bon nombre de fois.
Les deux imports `from fastApiProject.main import app` de app/tests/conftest.py
restent dans leur fixture (volontaire).
"""
import ast
import sys
from pathlib import Path

LOTS = {
    "1": {
        "app/tests/conftest.py": [
            ("import logging", 1), ("import os", 1), ("import traceback", 1), ("import sys", 1),
        ],
        "app/tests/test_integration/test_groupes_identifiants.py": [("from datetime import timedelta", 2)],
        "app/tests/test_integration/test_images_controle_acces.py": [("import sys", 1)],
        "app/tests/test_integration/test_sessions_templates_clone.py": [("from pydantic_core import ValidationError", 1)],
        "app/tests/unit_test/test_sessions_templates_crud.py": [("import time", 1)],
        "app/tests/unit_test/test_consommation_service.py": [("from bson import ObjectId", 1)],
        "app/tests/test_endpoint/test_videos_registre.py": [("from bson import ObjectId", 1)],
        "app/tests/unit_test/test_droits_modeles_application.py": [
            ("from datetime import timedelta", 4),
            ("from uuid import uuid4", 4),
            ("from app.core.security import hash_password", 5),
            ("from bson import ObjectId", 5),
        ],
    },
    "2": {
        "app/tests/test_endpoint/conftest.py": [
            ("from app.services.mail_service import MailService", 1),
            ("from app.api.endpoints.login import limiter", 1),
        ],
        "app/tests/test_integration/conftest.py": [("from app.services.mail_service import MailService", 1)],
        "app/tests/test_endpoint/test_videos_registre.py": [("from app.api.endpoints.video import video_service", 2)],
        "app/tests/unit_test/test_budget_service.py": [("from app.api.dependencies import check_budget", 5)],
    },
}


def abandon(message):
    print("ABANDON : " + message)
    print("Rien n'a été écrit.")
    sys.exit(1)


def lire(chemin):
    if not Path(chemin).exists():
        abandon("fichier introuvable : " + chemin + " (lancer depuis fastApiProject)")
    with open(chemin, "r", encoding="utf-8", newline="") as fichier:
        return fichier.read()


def est_standard(module):
    return module.split(".")[0] in sys.stdlib_module_names


def nom_module(noeud):
    if isinstance(noeud, ast.Import):
        return noeud.names[0].name
    return noeud.module or ""


def cle_tri(noeud):
    if isinstance(noeud, ast.Import):
        return (0, nom_module(noeud).lower())
    return (1, nom_module(noeud).lower())


def est_standard(noeud):
    if isinstance(noeud, ast.ImportFrom) and noeud.level > 0:
        return False
    return nom_module(noeud).split(".")[0] in sys.stdlib_module_names


def rendre(module, noms):
    noms = sorted(noms)
    une_ligne = "from " + module + " import " + ", ".join(noms)
    if len(une_ligne) <= 88:
        return [une_ligne]
    return ["from " + module + " import ("] + ["    " + n + "," for n in noms] + [")"]


def noeuds_de_tete(texte):
    tete = []
    for noeud in ast.parse(texte).body:
        if isinstance(noeud, (ast.Import, ast.ImportFrom)):
            tete.append(noeud)
    return tete


def deja_present(tete, voulu):
    nom = voulu.names[0].name
    for noeud in tete:
        if isinstance(voulu, ast.Import) and isinstance(noeud, ast.Import):
            for alias in noeud.names:
                if alias.name == nom and alias.asname is None:
                    return True
        if isinstance(voulu, ast.ImportFrom) and isinstance(noeud, ast.ImportFrom):
            if noeud.module == voulu.module and noeud.level == 0:
                for alias in noeud.names:
                    if alias.name == nom:
                        return True
    return False


def ajouter_en_tete(texte, voulu, chemin):
    """Ajoute l'import voulu (un noeud) dans les imports de tête ; renvoie le nouveau texte."""
    lignes = texte.split("\n")
    tete = noeuds_de_tete(texte)
    if not tete:
        abandon(chemin + " : aucun import de tête trouvé")
    if deja_present(tete, voulu):
        return texte
    # fusion dans un 'from' de tête du même module
    if isinstance(voulu, ast.ImportFrom):
        for noeud in tete:
            if isinstance(noeud, ast.ImportFrom) and noeud.module == voulu.module and noeud.level == 0:
                bloc = lignes[noeud.lineno - 1:noeud.end_lineno]
                for ligne in bloc:
                    if "#" in ligne or "*" in ligne:
                        abandon(chemin + " : import de tête à fusionner avec commentaire ou étoile (" + voulu.module + ")")
                noms = []
                for alias in noeud.names:
                    if alias.asname is not None:
                        abandon(chemin + " : import de tête avec alias à fusionner (" + voulu.module + ")")
                    noms.append(alias.name)
                noms.append(voulu.names[0].name)
                lignes[noeud.lineno - 1:noeud.end_lineno] = rendre(voulu.module, noms)
                return "\n".join(lignes)
    if isinstance(voulu, ast.Import):
        ligne_neuve = "import " + voulu.names[0].name
    else:
        ligne_neuve = "from " + voulu.module + " import " + voulu.names[0].name
    # blocs d'imports de tête : suites sans ligne vide entre deux imports
    blocs = []
    courant = []
    for noeud in tete:
        if courant and noeud.lineno - courant[-1].end_lineno > 1:
            blocs.append(courant)
            courant = []
        courant.append(noeud)
    blocs.append(courant)
    choisi = None
    for bloc in blocs:
        if est_standard(bloc[0]) == est_standard(voulu):
            choisi = bloc
            break
    if choisi is None:
        if est_standard(voulu):
            position = tete[0].lineno - 1
            lignes[position:position] = [ligne_neuve, ""]
        else:
            position = tete[-1].end_lineno
            lignes[position:position] = ["", ligne_neuve]
        return "\n".join(lignes)
    position = choisi[-1].end_lineno
    for noeud in choisi:
        if cle_tri(noeud) > cle_tri(voulu):
            position = noeud.lineno - 1
            break
    lignes[position:position] = [ligne_neuve]
    return "\n".join(lignes)


def traiter(chemin, imports):
    texte = lire(chemin)
    lignes = texte.split("\n")
    dans_fonctions = {}
    for noeud in ast.walk(ast.parse(texte)):
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for interieur in ast.walk(noeud):
                if isinstance(interieur, (ast.Import, ast.ImportFrom)):
                    dans_fonctions[interieur.lineno] = interieur
    textes_voulus = []
    for voulu, attendu in imports:
        textes_voulus.append(voulu)
        trouves = 0
        for numero in dans_fonctions:
            if lignes[numero - 1].strip() == voulu:
                trouves += 1
        if trouves != attendu:
            abandon(chemin + " : '" + voulu + "' trouvé " + str(trouves) + " fois (" + str(attendu) + " attendue(s))")
    numeros = []
    modeles = {}
    for numero in sorted(dans_fonctions):
        courant = lignes[numero - 1].strip()
        if courant in textes_voulus:
            numeros.append(numero)
            modeles[courant] = dans_fonctions[numero]
    for numero in reversed(numeros):
        position = numero - 1
        del lignes[position]
        if position < len(lignes) and lignes[position].strip() == "":
            avant = lignes[position - 1]
            if avant.strip() == "" or avant.rstrip().endswith(":"):
                del lignes[position]
    texte = "\n".join(lignes)
    for voulu in sorted(modeles, key=lambda t: cle_tri(modeles[t])):
        texte = ajouter_en_tete(texte, modeles[voulu], chemin)
    return texte


if len(sys.argv) != 2 or sys.argv[1] not in LOTS:
    abandon("usage : python maj_imports_tests.py 1|2")

resultats = {}
for chemin, imports in LOTS[sys.argv[1]].items():
    resultats[chemin] = traiter(chemin, imports)
for chemin, contenu in resultats.items():
    ast.parse(contenu)
for chemin, contenu in resultats.items():
    with open(chemin, "w", encoding="utf-8", newline="") as fichier:
        fichier.write(contenu)
print("OK : lot " + sys.argv[1] + ", " + str(len(resultats)) + " fichiers modifiés")
for chemin in resultats:
    print("  " + chemin)
