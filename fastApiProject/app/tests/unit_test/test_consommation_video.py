"""Tests unitaires du registre pour les vidéos : réservation, finalisation, libération.

Le CRUD est remplacé par un faux qui reproduit la règle clé : un règlement ne s'applique qu'à une ligne réservée.
"""

import logging

import pytest
from app.models.consommation_model import (
    RESERVATION_VIDEO_DEFAUT_USD_MICROS,
    StatutConsommation,
    StatutCout,
)
from app.services.base import ServiceBase
from app.services.consommation_service import ConsommationService
from pymongo.errors import PyMongoError


@pytest.fixture
def caplog(caplog):
    """Le logger de l'application ne propage pas vers la racine : on y branche la capture de pytest."""
    journal = logging.getLogger("app.services.consommation_service")
    journal.addHandler(caplog.handler)
    yield caplog
    journal.removeHandler(caplog.handler)


class CrudFactice:
    def __init__(self):
        self.lignes = {}
        self.erreur = None

    def ajouter(self, document):
        if self.erreur is not None:
            raise self.erreur
        existante = self.lignes.get(document["request_id"])
        if existante is not None:
            return existante, False
        self.lignes[document["request_id"]] = document
        return document, True

    def obtenir_par_request_id(self, request_id):
        return self.lignes.get(request_id)

    def finaliser(self, request_id, cost_usd_micros, cout_statut):
        ligne = self.lignes.get(request_id)
        if ligne is None or ligne["statut"] != StatutConsommation.RESERVEE.value:
            return False
        ligne.update(
            statut="finalisee",
            cost_usd_micros=cost_usd_micros,
            cout_statut=cout_statut.value,
        )
        return True

    def liberer(self, request_id):
        ligne = self.lignes.get(request_id)
        if ligne is None or ligne["statut"] != StatutConsommation.RESERVEE.value:
            return False
        ligne.update(statut="liberee")
        return True


@pytest.fixture
def crud(monkeypatch):
    faux_crud = CrudFactice()
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr(
        "app.services.consommation_service.ConsommationCRUD", lambda: faux_crud
    )
    return faux_crud


@pytest.fixture
def service(crud):
    return ConsommationService()


def reserver(service, **surcharges):
    parametres = {
        "organism_id": "org-1",
        "user_email": "eleve@example.com",
        "modelused": "amazon-nova-reel-1-0",
        "public_id": "pub-1",
        "tokens_in": 12,
        "ref_collection": "video_db",
        "ref_id": "abc123",
    }
    parametres.update(surcharges)
    return service.reserver_video(**parametres)


class TestReservation:
    def test_ligne_reservee_avec_estimation_par_defaut(self, service):
        ligne = reserver(service)
        assert ligne["type"] == "video"
        assert ligne["statut"] == "reservee"
        assert ligne["cout_statut"] == "estime"
        assert ligne["reserved_usd_micros"] == RESERVATION_VIDEO_DEFAUT_USD_MICROS
        assert ligne["cost_usd_micros"] is None
        assert ligne["finalisee_at"] is None
        assert ligne["organism_id"] == "org-1"
        assert ligne["request_id"] == "video:pub-1"
        assert (ligne["ref_collection"], ligne["ref_id"]) == ("video_db", "abc123")

    def test_le_cout_annonce_par_le_fournisseur_sert_d_estimation(self, service):
        ligne = reserver(service, cout_annonce_usd=0.48)
        assert ligne["reserved_usd_micros"] == 480_000

    def test_cout_annonce_nul_retombe_sur_l_estimation_par_defaut(self, service):
        ligne = reserver(service, cout_annonce_usd=0.0)
        assert ligne["reserved_usd_micros"] == RESERVATION_VIDEO_DEFAUT_USD_MICROS

    def test_superadmin_sans_organisme(self, service):
        assert reserver(service, organism_id=None)["organism_id"] is None

    def test_deuxieme_reservation_du_meme_public_id_ne_cree_pas_de_doublon(
        self, service, crud
    ):
        reserver(service)
        reserver(service)
        assert len(crud.lignes) == 1

    def test_ne_leve_jamais_d_exception(self, service, crud, caplog):
        crud.erreur = PyMongoError("base indisponible")
        with caplog.at_level(logging.CRITICAL):
            assert reserver(service) is None
        assert "Réservation vidéo non écrite" in caplog.text


class TestFinalisation:
    def test_cout_reel_remplace_la_reservation(self, service, crud):
        reserver(service)
        assert service.finaliser_video(public_id="pub-1", cout_reel_usd=0.42) is True
        ligne = crud.lignes["video:pub-1"]
        assert ligne["statut"] == "finalisee"
        assert ligne["cost_usd_micros"] == 420_000
        assert ligne["cout_statut"] == StatutCout.FOURNI.value

    def test_cout_absent_est_marque_manquant_sans_montant(self, service, crud):
        reserver(service)
        assert service.finaliser_video(public_id="pub-1", cout_reel_usd=0.0) is True
        ligne = crud.lignes["video:pub-1"]
        assert ligne["cout_statut"] == StatutCout.MANQUANT.value
        assert ligne["cost_usd_micros"] is None

    def test_second_reglement_ignore(self, service, crud):
        reserver(service)
        service.finaliser_video(public_id="pub-1", cout_reel_usd=0.42)
        assert service.finaliser_video(public_id="pub-1", cout_reel_usd=9.99) is False
        assert crud.lignes["video:pub-1"]["cost_usd_micros"] == 420_000

    def test_sans_reservation_mais_avec_contexte_ecrit_la_ligne_finalisee(
        self, service, crud
    ):
        regle = service.finaliser_video(
            public_id="pub-2",
            cout_reel_usd=0.30,
            organism_id="org-1",
            user_email="eleve@example.com",
            modelused="amazon-nova-reel-1-0",
            tokens_in=5,
            ref_collection="video_db",
            ref_id="def456",
        )
        assert regle is True
        ligne = crud.lignes["video:pub-2"]
        assert ligne["statut"] == "finalisee"
        assert ligne["cost_usd_micros"] == 300_000
        assert ligne["finalisee_at"] is not None

    def test_sans_reservation_ni_contexte_journalise_en_critique(
        self, service, crud, caplog
    ):
        with caplog.at_level(logging.CRITICAL):
            assert (
                service.finaliser_video(public_id="pub-3", cout_reel_usd=0.30) is False
            )
        assert crud.lignes == {}
        assert "à écrire à la main" in caplog.text

    def test_apres_liberation_ne_fait_rien(self, service, crud):
        reserver(service)
        service.liberer_video(public_id="pub-1")
        assert service.finaliser_video(public_id="pub-1", cout_reel_usd=0.42) is False
        assert crud.lignes["video:pub-1"]["statut"] == "liberee"

    def test_ne_leve_jamais_d_exception(self, service, crud, monkeypatch, caplog):
        def en_panne(*args, **kwargs):
            raise PyMongoError("base indisponible")

        monkeypatch.setattr(crud, "finaliser", en_panne)
        with caplog.at_level(logging.CRITICAL):
            assert (
                service.finaliser_video(public_id="pub-1", cout_reel_usd=0.42) is False
            )
        assert "non écrit" in caplog.text


class TestLiberation:
    def test_libere_la_reservation(self, service, crud):
        reserver(service)
        assert service.liberer_video(public_id="pub-1") is True
        assert crud.lignes["video:pub-1"]["statut"] == "liberee"

    def test_second_appel_ignore(self, service):
        reserver(service)
        service.liberer_video(public_id="pub-1")
        assert service.liberer_video(public_id="pub-1") is False

    def test_apres_finalisation_ne_fait_rien(self, service, crud):
        reserver(service)
        service.finaliser_video(public_id="pub-1", cout_reel_usd=0.42)
        assert service.liberer_video(public_id="pub-1") is False
        assert crud.lignes["video:pub-1"]["statut"] == "finalisee"

    def test_cout_signale_sur_un_echec_est_journalise_pour_le_rapprochement(
        self, service, caplog
    ):
        reserver(service)
        with caplog.at_level(logging.WARNING):
            service.liberer_video(public_id="pub-1", cout_signale_usd=0.25)
        assert "rapprochement" in caplog.text

    def test_aucune_reservation_n_est_pas_une_erreur(self, service):
        assert service.liberer_video(public_id="inconnue") is False

    def test_ne_leve_jamais_d_exception(self, service, crud, monkeypatch):
        def en_panne(*args, **kwargs):
            raise PyMongoError("base indisponible")

        monkeypatch.setattr(crud, "liberer", en_panne)
        assert service.liberer_video(public_id="pub-1") is False
