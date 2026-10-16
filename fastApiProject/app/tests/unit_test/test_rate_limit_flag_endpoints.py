"""Chaque routeur à limitation de débit définit son `Limiter` une seule fois, avec le drapeau DISABLE_RATE_LIMIT.

Un second `limiter = Limiter(...)` plus bas dans le fichier écraserait le premier et rendrait la limitation
impossible à désactiver (tests, CI) : c'était le cas de video.py.
"""

import ast
from pathlib import Path

import pytest

DOSSIER = Path(__file__).resolve().parents[2] / "api" / "endpoints"
FICHIERS = ["video.py", "image.py", "prompts.py", "login.py", "finalize_auth.py", "csv_import.py"]


def _affectations_limiter(fichier: str) -> list[ast.Assign]:
    arbre = ast.parse((DOSSIER / fichier).read_text(encoding="utf-8"))
    return [
        noeud
        for noeud in arbre.body
        if isinstance(noeud, ast.Assign) and any(isinstance(c, ast.Name) and c.id == "limiter" for c in noeud.targets)
    ]


@pytest.mark.parametrize("fichier", FICHIERS)
def test_limiter_defini_une_seule_fois_avec_le_drapeau(fichier):
    affectations = _affectations_limiter(fichier)
    assert len(affectations) == 1, f"{fichier} : `limiter` est défini {len(affectations)} fois"
    mots_cles = {mot.arg for mot in affectations[0].value.keywords}
    assert "enabled" in mots_cles, f"{fichier} : le Limiter ne tient pas compte de DISABLE_RATE_LIMIT"
