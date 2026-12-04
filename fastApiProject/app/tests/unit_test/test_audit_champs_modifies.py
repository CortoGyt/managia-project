"""
Champs listés dans fields_changed des traces d'audit : seuls les vrais changements comptent.
"""

from app.core.audit import champs_modifies, lire_etat_avant
from app.core.exceptions import AppException
from fastapi import HTTPException
from pydantic import BaseModel


class Groupe(BaseModel):
    name: str
    membres: list[str]


def test_un_champ_renvoye_a_l_identique_n_est_pas_liste():
    avant = {"name": "A", "membres": ["1", "2"]}
    apres = {"name": "B", "membres": ["1", "2"]}
    assert champs_modifies({"name": "B", "membres": ["1", "2"]}, avant, apres) == "name"


def test_aucun_changement_donne_aucun():
    etat = {"nom": "Isen", "ville": "Brest"}
    assert champs_modifies({"nom": "Isen", "ville": "Brest"}, etat, dict(etat)) == "aucun"


def test_un_champ_efface_compte_comme_modifie():
    avant = {"nom": "Isen", "siren": "123456782"}
    apres = {"nom": "Isen"}
    assert champs_modifies({"siren": None}, avant, apres) == "siren"


def test_effacer_un_champ_deja_absent_ne_compte_pas():
    etat = {"nom": "Isen"}
    assert champs_modifies({"siren": None}, etat, dict(etat)) == "aucun"


def test_un_champ_invisible_en_lecture_est_garde_s_il_a_une_valeur():
    etat = {"email": "a@exemple.fr"}
    assert champs_modifies({"mot_de_passe": "x"}, etat, dict(etat)) == "mot_de_passe"


def test_sans_etat_avant_tous_les_champs_envoyes_sont_gardes():
    assert champs_modifies({"name": "B", "membres": []}, None, {"name": "B", "membres": []}) == "name,membres"


def test_les_modeles_pydantic_sont_compares_comme_des_dicts():
    avant = Groupe(name="A", membres=["1"])
    apres = Groupe(name="A", membres=["1", "2"])
    assert champs_modifies({"name": "A", "membres": ["1", "2"]}, avant, apres) == "membres"


def test_une_lecture_refusee_donne_un_etat_avant_vide():
    def lecture_http():
        raise HTTPException(status_code=404, detail="Introuvable")

    def lecture_app():
        raise AppException("Introuvable", 404)

    assert lire_etat_avant(lecture_http) is None
    assert lire_etat_avant(lecture_app) is None
    assert lire_etat_avant(lambda: Groupe(name="A", membres=[])) == {"name": "A", "membres": []}
