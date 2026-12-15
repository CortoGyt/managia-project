"""Tests d'intégration du compteur atomique utilisé pour la numérotation des factures.

Chaque test travaille sur une clé de compteur unique, supprimée à la fin : aucun autre
document n'est touché.
"""

import os
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from app.crud.counter_crud import CounterCRUD


@pytest.fixture
def counter_crud(mongo_access):
    return CounterCRUD()


@pytest.fixture
def cle_test(counter_crud):
    cle = f"test-compteur-{uuid.uuid4().hex}"
    yield cle
    counter_crud.db.delete_one({"_id": cle})


def _sauter_si_transactions_indisponibles():
    if os.environ.get("DISABLE_TRANSACTIONS") == "1":
        pytest.skip("Transactions indisponibles (replica set non prêt)")


@pytest.mark.integration
class TestCrudDesCompteurs:

    def test_valeurs_consecutives_sans_trou(self, counter_crud, cle_test):
        valeurs = []
        for _ in range(5):
            valeurs.append(counter_crud.obtenir_valeur_suivante(cle_test))
        assert valeurs == [1, 2, 3, 4, 5]

    def test_cles_independantes(self, counter_crud, cle_test):
        autre_cle = cle_test + "-autre"
        try:
            assert counter_crud.obtenir_valeur_suivante(cle_test) == 1
            assert counter_crud.obtenir_valeur_suivante(cle_test) == 2
            assert counter_crud.obtenir_valeur_suivante(autre_cle) == 1
            assert counter_crud.obtenir_valeur_suivante(cle_test) == 3
        finally:
            counter_crud.db.delete_one({"_id": autre_cle})

    def test_lecture_sans_compteur_renvoie_zero(self, counter_crud, cle_test):
        assert counter_crud.obtenir_valeur(cle_test) == 0

    def test_lecture_ne_consomme_pas_de_numero(self, counter_crud, cle_test):
        counter_crud.obtenir_valeur_suivante(cle_test)
        assert counter_crud.obtenir_valeur(cle_test) == 1
        assert counter_crud.obtenir_valeur(cle_test) == 1
        assert counter_crud.obtenir_valeur_suivante(cle_test) == 2

    def test_alignement_ne_diminue_jamais(self, counter_crud, cle_test):
        for _ in range(3):
            counter_crud.obtenir_valeur_suivante(cle_test)
        assert counter_crud.aligner_sur_minimum(cle_test, 2) == 3
        assert counter_crud.aligner_sur_minimum(cle_test, 10) == 10
        assert counter_crud.obtenir_valeur_suivante(cle_test) == 11

    def test_alignement_sur_compteur_inexistant(self, counter_crud, cle_test):
        assert counter_crud.aligner_sur_minimum(cle_test, 5) == 5
        assert counter_crud.obtenir_valeur_suivante(cle_test) == 6

    def test_alignement_refuse_valeur_negative(self, counter_crud, cle_test):
        with pytest.raises(ValueError):
            counter_crud.aligner_sur_minimum(cle_test, -1)

    def test_assurer_existence_cree_le_compteur_a_zero(self, counter_crud, cle_test):
        assert counter_crud.db.find_one({"_id": cle_test}) is None
        counter_crud.assurer_existence(cle_test)
        assert counter_crud.db.find_one({"_id": cle_test})["seq"] == 0
        assert counter_crud.obtenir_valeur_suivante(cle_test) == 1

    def test_assurer_existence_ne_remet_jamais_un_compteur_a_zero(self, counter_crud, cle_test):
        counter_crud.obtenir_valeur_suivante(cle_test)
        counter_crud.obtenir_valeur_suivante(cle_test)
        counter_crud.assurer_existence(cle_test)
        assert counter_crud.obtenir_valeur(cle_test) == 2

    def test_concurrence_sans_doublon_ni_trou(self, counter_crud, cle_test):
        """30 appels simultanés sur un compteur qui n'existe pas encore :
        chaque valeur de 1 à 30 doit être attribuée exactement une fois."""
        nombre_appels = 30

        with ThreadPoolExecutor(max_workers=10) as executeur:
            futurs = []
            for _ in range(nombre_appels):
                futurs.append(executeur.submit(counter_crud.obtenir_valeur_suivante, cle_test))
            resultats = []
            for futur in futurs:
                resultats.append(futur.result())

        assert sorted(resultats) == list(range(1, nombre_appels + 1))
        assert counter_crud.obtenir_valeur(cle_test) == nombre_appels

    def test_transaction_annulee_ne_consomme_pas_de_numero(self, counter_crud, cle_test):
        _sauter_si_transactions_indisponibles()

        with counter_crud.client.start_session() as session:
            session.start_transaction()
            assert counter_crud.obtenir_valeur_suivante(cle_test, session=session) == 1
            session.abort_transaction()

        assert counter_crud.obtenir_valeur(cle_test) == 0
        assert counter_crud.obtenir_valeur_suivante(cle_test) == 1

    def test_transaction_validee_conserve_la_valeur(self, counter_crud, cle_test):
        _sauter_si_transactions_indisponibles()

        with counter_crud.client.start_session() as session:
            session.start_transaction()
            assert counter_crud.obtenir_valeur_suivante(cle_test, session=session) == 1
            session.commit_transaction()

        assert counter_crud.obtenir_valeur(cle_test) == 1
        assert counter_crud.obtenir_valeur_suivante(cle_test) == 2
