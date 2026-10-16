"""_process_file refuse un fichier trop gros sans le lire en entier."""

import asyncio
from types import SimpleNamespace

import pytest
from app.core.constants import MAX_FILE_SIZE_BYTES
from app.services.prompt_service import PromptService
from fastapi import HTTPException


class FauxFichier:
    def __init__(self, taille_reelle, taille_annoncee="identique", nom="image.png"):
        self.filename = nom
        self.size = taille_reelle if taille_annoncee == "identique" else taille_annoncee
        self._taille_reelle = taille_reelle
        self.octets_demandes = None

    async def read(self, nombre=-1):
        self.octets_demandes = nombre
        return b"x" * (self._taille_reelle if nombre < 0 else min(nombre, self._taille_reelle))


def _traiter(fichier):
    service = object.__new__(PromptService)
    service._encoding = SimpleNamespace(encode=lambda texte: texte.split())
    return asyncio.run(service._process_file(fichier))


def test_fichier_valide_est_encode():
    resultat = _traiter(FauxFichier(1000))
    assert resultat["image_name"] == "image.png"
    assert resultat["image_base64"]


def test_fichier_exactement_a_la_limite_est_accepte():
    assert _traiter(FauxFichier(MAX_FILE_SIZE_BYTES))["image_base64"]


def test_taille_annoncee_trop_grande_refusee_sans_lecture():
    fichier = FauxFichier(MAX_FILE_SIZE_BYTES + 1)
    with pytest.raises(HTTPException) as info:
        _traiter(fichier)
    assert info.value.status_code == 413
    assert fichier.octets_demandes is None


def test_taille_inconnue_lecture_bornee():
    fichier = FauxFichier(MAX_FILE_SIZE_BYTES * 3, taille_annoncee=None)
    with pytest.raises(HTTPException) as info:
        _traiter(fichier)
    assert info.value.status_code == 413
    assert fichier.octets_demandes == MAX_FILE_SIZE_BYTES + 1


def test_sans_fichier():
    assert _traiter(None) == {"image_base64": None, "image_name": None}
