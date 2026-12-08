"""Import CSV : un seul formateur par groupe, lu sur n'importe quelle ligne du groupe."""

import pandas as pd
import pytest
from app.core.exceptions import ValidationException
from app.services.csv_service import CsvService

COLONNES = ["Groupe", "Formateur_NOM", "Formateur_Prénom", "Formateur_mail", "Eleve_NOM", "Eleve_Prenom", "Eleve_Mail"]


@pytest.fixture
def service():
    return CsvService()


def _tableau(service, lignes):
    """Construit le tableau tel qu'il sort du nettoyage (groupes recopiés, emails en minuscules)."""
    return service._nettoyer_dataframe(pd.DataFrame(lignes, columns=COLONNES))


def test_deux_formateurs_differents_dans_un_groupe_sont_refuses(service):
    df = _tableau(service, [
        ["G1", "DUPONT", "Anne", "anne@test.fr", "MARTIN", "Luc", "luc@test.fr"],
        ["G1", "DURAND", "Paul", "Paul@Test.fr", "PETIT", "Zoe", "zoe@test.fr"],
        ["G2", "DUPONT", "Anne", "anne@test.fr", "ROUX", "Lea", "lea@test.fr"],
    ])
    with pytest.raises(ValidationException) as erreur:
        service._verifier_un_formateur_par_groupe("import.csv", df)
    assert erreur.value.message == "Un seul formateur par groupe. Plusieurs formateurs pour : G1 (anne@test.fr, paul@test.fr)"


def test_le_meme_formateur_repete_ou_absent_des_lignes_suivantes_est_accepte(service):
    df = _tableau(service, [
        ["G1", "DUPONT", "Anne", "anne@test.fr", "MARTIN", "Luc", "luc@test.fr"],
        ["G1", "DUPONT", "Anne", "ANNE@test.fr", "PETIT", "Zoe", "zoe@test.fr"],
        ["", "", "", "", "ROUX", "Lea", "lea@test.fr"],
    ])
    service._verifier_un_formateur_par_groupe("import.csv", df)


def test_le_formateur_est_lu_meme_s_il_n_est_pas_sur_la_premiere_ligne_du_groupe(service):
    df = _tableau(service, [
        ["G1", "", "", "", "MARTIN", "Luc", "luc@test.fr"],
        ["G1", "DUPONT", "Anne", "anne@test.fr", "PETIT", "Zoe", "zoe@test.fr"],
    ])
    lignes = service._grouper_lignes(df)
    formateurs = [ligne for ligne in lignes if ligne["type"] == "formateur"]
    assert [(f["Groupe"], f["Formateur_mail"]) for f in formateurs] == [("G1", "anne@test.fr")]
    assert sorted(ligne["Eleve_Mail"] for ligne in lignes if ligne["type"] == "eleve") == ["luc@test.fr", "zoe@test.fr"]


def test_un_seul_formateur_par_groupe_dans_l_apercu(service):
    df = _tableau(service, [
        ["G1", "DUPONT", "Anne", "anne@test.fr", "MARTIN", "Luc", "luc@test.fr"],
        ["G1", "DUPONT", "Anne", "anne@test.fr", "PETIT", "Zoe", "zoe@test.fr"],
    ])
    lignes = service._grouper_lignes(df)
    assert sum(1 for ligne in lignes if ligne["type"] == "formateur") == 1
