"""Contrôles du fichier CSV avant import : extension, fichier vide, messages en français."""

import asyncio
from types import SimpleNamespace

import pandas as pd
import pytest
from app.api.endpoints import csv_import
from app.core.exceptions import InvalidFileException, ValidationException
from app.services.csv_service import CsvService
from fastapi import HTTPException

ENTETE = "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"


@pytest.fixture
def service():
    return CsvService()


def test_l_extension_est_acceptee_quelle_que_soit_la_casse(service):
    service._verifier_format_fichier("IMPORT.CSV")
    service._verifier_format_fichier("import.Csv")


def test_un_fichier_qui_n_est_pas_un_csv_est_refuse_en_francais(service):
    with pytest.raises(InvalidFileException) as erreur:
        service._verifier_format_fichier("import.xlsx")
    assert erreur.value.message == "Le fichier doit être au format CSV (.csv)"


@pytest.mark.parametrize("contenu", [b"", b"   \n", b"\xef\xbb\xbf"])
def test_un_fichier_vide_est_refuse(service, contenu):
    with pytest.raises(InvalidFileException) as erreur:
        service._analyser_csv("vide.csv", contenu)
    assert erreur.value.message == "Le fichier CSV est vide"


def test_un_fichier_avec_seulement_l_en_tete_est_refuse(service):
    with pytest.raises(InvalidFileException) as erreur:
        service._analyser_csv("entete.csv", ENTETE.encode())
    assert "aucune ligne de données" in erreur.value.message


def test_les_colonnes_manquantes_sont_signalees_en_francais(service):
    df = pd.DataFrame({"Groupe": ["G1"], "Eleve_Mail": ["a@example.com"]})
    with pytest.raises(ValidationException) as erreur:
        service._verifier_colonnes("partiel.csv", df)
    assert erreur.value.message.startswith("Colonnes obligatoires manquantes : Formateur_NOM")


def test_une_liste_vide_est_refusee_en_francais(service):
    with pytest.raises(ValidationException) as erreur:
        service.confirmer_import([])
    assert erreur.value.message == "Aucune donnée à importer"


class _FauxFichierXlsx:
    filename = "import.xlsx"

    async def read(self, nombre=-1):
        return b"x"


def test_l_endpoint_renvoie_le_message_en_francais_et_pas_le_texte_de_journal():
    """Le détail HTTP 400 de /process est le message utilisateur, pas log_details (en anglais)."""
    fonction = csv_import.traiter_csv_pour_apercu.__wrapped__
    with pytest.raises(HTTPException) as erreur:
        asyncio.run(fonction(None, _FauxFichierXlsx(), SimpleNamespace(email="admin@test.fr")))
    assert erreur.value.status_code == 400
    assert erreur.value.detail == "Le fichier doit être au format CSV (.csv)"
