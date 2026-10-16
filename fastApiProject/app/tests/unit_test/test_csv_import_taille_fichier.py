"""POST /csv/process : la lecture du fichier est bornée, un fichier trop gros est refusé en 400."""

import asyncio
from types import SimpleNamespace

import pytest
from app.api.endpoints import csv_import
from app.core.constants import MAX_FILE_SIZE_BYTES
from app.core.exceptions import InvalidFileException
from fastapi import HTTPException


class FauxFichier:
    filename = "import.csv"

    def __init__(self, taille_reelle):
        self.taille_reelle = taille_reelle
        self.octets_demandes = None

    async def read(self, nombre=-1):
        self.octets_demandes = nombre
        return b"x" * (self.taille_reelle if nombre < 0 else min(nombre, self.taille_reelle))


def _appeler(fichier, monkeypatch):
    recu = {}

    def faux_apercu(nom, contenu, utilisateur):
        recu["taille"] = len(contenu)
        if len(contenu) > MAX_FILE_SIZE_BYTES:
            raise InvalidFileException("Fichier trop volumineux", log_details="trop gros")
        return {"success": True, "count": 0}

    monkeypatch.setattr(csv_import.csv_service, "process_preview", faux_apercu)
    fonction = csv_import.process_csv_for_preview.__wrapped__
    utilisateur = SimpleNamespace(email="admin@test.fr")
    resultat = asyncio.run(fonction(None, fichier, utilisateur))
    return resultat, recu


def test_petit_fichier_lu_normalement(monkeypatch):
    fichier = FauxFichier(2000)
    resultat, recu = _appeler(fichier, monkeypatch)
    assert resultat["success"] is True
    assert recu["taille"] == 2000


def test_fichier_enorme_lu_au_plus_limite_plus_un_et_refuse(monkeypatch):
    fichier = FauxFichier(MAX_FILE_SIZE_BYTES * 4)
    with pytest.raises(HTTPException) as info:
        _appeler(fichier, monkeypatch)
    assert info.value.status_code == 400
    assert fichier.octets_demandes == MAX_FILE_SIZE_BYTES + 1
