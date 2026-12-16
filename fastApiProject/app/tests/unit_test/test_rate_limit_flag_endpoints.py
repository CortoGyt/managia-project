"""Chaque routeur à limitation de débit définit son `Limiter` une seule fois, avec le drapeau DISABLE_RATE_LIMIT.

Un second `limiter = Limiter(...)` plus bas dans le fichier écraserait le premier et rendrait la limitation
impossible à désactiver (tests, CI).
"""

import ast
from pathlib import Path

import pytest

DOSSIER = Path(__file__).resolve().parents[2] / "api" / "endpoints"
FICHIERS = ["video.py", "image.py", "prompts.py", "login.py", "finalize_auth.py", "csv_import.py"]


def _affectations_limiter(fichier: str) -> list[ast.Assign]:
    arbre = ast.parse((DOSSIER / fichier).read_text(encoding="utf-8"))
    affectations = []
    for noeud in arbre.body:
        if not isinstance(noeud, ast.Assign):
            continue
        for cible in noeud.targets:
            if isinstance(cible, ast.Name) and cible.id == "limiter":
                affectations.append(noeud)
                break
    return affectations


@pytest.mark.parametrize("fichier", FICHIERS)
def test_limiter_defini_une_seule_fois_avec_le_drapeau(fichier):
    affectations = _affectations_limiter(fichier)
    assert len(affectations) == 1, f"{fichier} : `limiter` est défini {len(affectations)} fois"
    mots_cles = set()
    for mot in affectations[0].value.keywords:
        mots_cles.add(mot.arg)
    assert "enabled" in mots_cles, f"{fichier} : le Limiter ne tient pas compte de DISABLE_RATE_LIMIT"
