"""Tests unitaires du service du registre de consommation : construction de la ligne et robustesse.

Le CRUD est remplacé par un faux, aucune base n'est utilisée.
"""

import pytest
from app.models.consommation_model import TypeConsommation
from app.services.base import ServiceBase
from app.services.consommation_service import ConsommationService
from pymongo.errors import PyMongoError


class CrudFactice:
    def __init__(self):
        self.lignes = []
        self.erreur = None

    def ajouter(self, document):
        if self.erreur is not None:
            raise self.erreur
        self.lignes.append(document)
        return document, True


@pytest.fixture
def crud(monkeypatch):
    faux_crud = CrudFactice()
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr("app.services.consommation_service.ConsommationCRUD", lambda: faux_crud)
    return faux_crud


@pytest.fixture
def service(crud):
    return ConsommationService()


def enregistrer(service, resultat, **surcharges):
    parametres = {
        "organism_id": "org-1",
        "user_email": "eleve@example.com",
        "type_appel": TypeConsommation.TEXT,
        "modelused": "gpt-4o-mini",
        "resultat_fournisseur": resultat,
        "tokens_in": 10,
        "tokens_out": 5,
    }
    parametres.update(surcharges)
    return service.enregistrer_appel(**parametres)


class TestConstructionDeLaLigne:

    def test_cout_fourni_est_converti_en_micro_dollars(self, service, crud):
        ligne = enregistrer(service, {"cost": 0.00032, "cost_found": True})

        assert ligne["cost_usd_micros"] == 320
        assert ligne["cout_statut"] == "fourni"
        assert ligne["statut"] == "finalisee"
        assert ligne["finalisee_at"] is not None
        assert crud.lignes == [ligne]

    def test_la_ligne_porte_l_imputation_et_les_tokens(self, service):
        ligne = enregistrer(service, {"cost": 0.001, "cost_found": True})

        assert ligne["organism_id"] == "org-1"
        assert ligne["user_email"] == "eleve@example.com"
        assert ligne["type"] == "text"
        assert ligne["modelused"] == "gpt-4o-mini"
        assert ligne["tokens_in"] == 10
        assert ligne["tokens_out"] == 5

    def test_cout_zero_renvoye_par_le_fournisseur_est_fourni(self, service):
        ligne = enregistrer(service, {"cost": 0.0, "cost_found": True})

        assert ligne["cost_usd_micros"] == 0
        assert ligne["cout_statut"] == "fourni"

    def test_cout_absent_de_la_reponse_est_manquant(self, service):
        ligne = enregistrer(service, {"cost": 0.0, "cost_found": False})

        assert ligne["cost_usd_micros"] is None
        assert ligne["cout_statut"] == "manquant"

    def test_sans_indicateur_la_presence_de_la_cle_cost_decide(self, service):
        assert enregistrer(service, {"cost": 0.002})["cout_statut"] == "fourni"
        assert enregistrer(service, {"generated_response": "texte"})["cout_statut"] == "manquant"

    def test_superadmin_sans_organisme(self, service):
        assert enregistrer(service, {"cost": 0.001}, organism_id=None)["organism_id"] is None

    def test_organisme_objectid_est_converti_en_chaine(self, service):
        from bson import ObjectId
        identifiant = ObjectId()

        assert enregistrer(service, {"cost": 0.001}, organism_id=identifiant)["organism_id"] == str(identifiant)

    def test_reference_et_comparaison_sont_conservees(self, service):
        ligne = enregistrer(
            service, {"cost": 0.001},
            type_appel=TypeConsommation.COMPARISON, comparison_id="cmp-1", request_id="cmp-1:2",
            ref_collection="prompt_db", ref_id="abc",
        )

        assert ligne["type"] == "comparison"
        assert ligne["comparison_id"] == "cmp-1"
        assert ligne["request_id"] == "cmp-1:2"
        assert ligne["ref_collection"] == "prompt_db"
        assert ligne["ref_id"] == "abc"

    def test_chaque_appel_a_une_cle_d_idempotence_distincte(self, service):
        premiere = enregistrer(service, {"cost": 0.001})
        seconde = enregistrer(service, {"cost": 0.001})

        assert premiere["request_id"] != seconde["request_id"]


class TestErreurDuFournisseur:

    def test_erreur_sans_cout_n_ecrit_rien(self, service, crud):
        resultat = enregistrer(service, {"generated_response": "", "cost": 0.0, "cost_found": False, "error": "panne"})

        assert resultat is None
        assert crud.lignes == []

    def test_erreur_avec_cout_ecrit_la_ligne(self, service, crud):
        ligne = enregistrer(service, {"generated_response": "", "cost": 0.004, "cost_found": True, "error": "panne"})

        assert ligne["cost_usd_micros"] == 4000
        assert len(crud.lignes) == 1


class TestRobustesse:

    def test_echec_d_ecriture_ne_leve_pas_d_exception(self, service, crud):
        crud.erreur = PyMongoError("base indisponible")

        assert enregistrer(service, {"cost": 0.001}) is None

    def test_ligne_invalide_ne_leve_pas_d_exception(self, service, crud):
        assert enregistrer(service, {"cost": 0.001}, user_email="") is None
        assert crud.lignes == []

    def test_cout_negatif_ne_leve_pas_d_exception(self, service, crud):
        assert enregistrer(service, {"cost": -1.0, "cost_found": True}) is None
        assert crud.lignes == []
