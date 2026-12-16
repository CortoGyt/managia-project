"""Tests du modèle des informations légales d'un organisme : SIREN, SIRET, TVA intracommunautaire,
IBAN, BIC, pays, capital et pénalités."""

import pytest
from app.models.infos_legales_model import CHAMPS_INFOS_LEGALES, InfosLegalesOrganisme
from pydantic import ValidationError

SIREN_OK = "552032534"
SIRET_OK = "44306184100047"   # SIREN 443061841
IBAN_OK = "FR7630006000011234567890189"


def test_tous_les_champs_sont_optionnels_et_sans_valeur_par_defaut():
    # Garantit qu'un OrganismeUpdate héritant de cette classe n'écrase rien par accident.
    infos = InfosLegalesOrganisme()
    assert infos.model_dump(exclude_none=True) == {}


def test_la_liste_des_champs_correspond_au_modele():
    champs_du_modele = sorted(InfosLegalesOrganisme.model_fields.keys())
    assert sorted(CHAMPS_INFOS_LEGALES) == champs_du_modele


def test_siren_avec_espaces_est_normalise():
    infos = InfosLegalesOrganisme(siren="552 032 534")
    assert infos.siren == SIREN_OK


def test_chaine_vide_devient_none():
    infos = InfosLegalesOrganisme(siren="", iban="  ", forme_juridique="   ", pays="")
    assert infos.model_dump(exclude_none=True) == {}


def test_siren_invalide_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(siren="123456789")


def test_siren_non_texte_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(siren=552032534)


def test_siret_valide_et_coherent_avec_le_siren():
    infos = InfosLegalesOrganisme(siren="443061841", siret=SIRET_OK)
    assert infos.siret == SIRET_OK


def test_siret_incoherent_avec_le_siren_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(siren=SIREN_OK, siret=SIRET_OK)


def test_siret_invalide_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(siret="44306184100048")


def test_tva_intracom_normalisee_en_majuscules_sans_espaces():
    infos = InfosLegalesOrganisme(tva_intracom="fr00 552032534")
    assert infos.tva_intracom == "FR00552032534"


def test_tva_francaise_qui_se_termine_par_le_siren_acceptee():
    infos = InfosLegalesOrganisme(siren=SIREN_OK, tva_intracom="FR00552032534")
    assert infos.tva_intracom == "FR00552032534"


def test_tva_francaise_qui_ne_se_termine_pas_par_le_siren_refusee():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(siren=SIREN_OK, tva_intracom="FR00123456789")


def test_tva_etrangere_non_recoupee_avec_le_siren():
    infos = InfosLegalesOrganisme(siren=SIREN_OK, tva_intracom="NL123456789B01")
    assert infos.tva_intracom == "NL123456789B01"


def test_tva_format_invalide_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(tva_intracom="1234")


def test_iban_normalise_et_valide():
    infos = InfosLegalesOrganisme(iban="fr76 3000 6000 0112 3456 7890 189")
    assert infos.iban == IBAN_OK


def test_iban_invalide_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(iban="FR7630006000011234567890188")


@pytest.mark.parametrize(
    "bic, attendu",
    [("agrifrpp", "AGRIFRPP"), ("AGRIFRPP839", "AGRIFRPP839")],
    ids=["8_caracteres", "11_caracteres"],
)
def test_bic_valide_en_8_et_11_caracteres(bic, attendu):
    assert InfosLegalesOrganisme(bic=bic).bic == attendu


def test_bic_invalide_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(bic="AGRI")


def test_pays_normalise_en_majuscules():
    assert InfosLegalesOrganisme(pays="fr").pays == "FR"


@pytest.mark.parametrize("pays", ["FRA", "F", "12", "é€"])
def test_pays_invalide_refuse(pays):
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(pays=pays)


def test_capital_negatif_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(capital_social_cents=-1)


def test_taux_penalites_hors_bornes_refuse():
    with pytest.raises(ValidationError):
        InfosLegalesOrganisme(taux_penalites_retard_bp_defaut=10001)
