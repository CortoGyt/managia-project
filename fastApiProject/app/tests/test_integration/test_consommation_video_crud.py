"""Tests d'intégration du registre pour les vidéos : règlement unique d'une réservation et rattrapage."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from app.crud.consommation_crud import ConsommationCRUD
from app.models.consommation_model import StatutCout

DEBUT = datetime(2026, 10, 1, tzinfo=timezone.utc)
FIN = datetime(2026, 11, 1, tzinfo=timezone.utc)


def identifiant():
    return uuid.uuid4().hex


def reservation(organism_id, **surcharges):
    document = {
        "organism_id": organism_id,
        "user_email": f"{identifiant()}@example.com",
        "type": "video",
        "modelused": "amazon-nova-reel-1-0",
        "tokens_in": 10,
        "tokens_out": 0,
        "statut": "reservee",
        "cout_statut": "estime",
        "cost_usd_micros": None,
        "reserved_usd_micros": 1_000_000,
        "request_id": f"video:{identifiant()}",
        "created_at": datetime(2026, 10, 10, tzinfo=timezone.utc),
        "finalisee_at": None,
    }
    document.update(surcharges)
    return document


@pytest.fixture
def crud(mongo_access):
    mongo_access.consommation_collection.create_index(
        "request_id", unique=True, partialFilterExpression={"request_id": {"$type": "string"}}
    )
    return ConsommationCRUD()


@pytest.fixture
def ajouter(crud, suivi_documents):
    def _ajouter(document):
        enregistree, _ = crud.ajouter(document)
        suivi_documents.suivre_document("consommation", enregistree["_id"])
        return enregistree
    return _ajouter


class TestFinaliser:

    def test_la_reservation_devient_une_ligne_finalisee_avec_le_cout_reel(self, crud, ajouter):
        org = identifiant()
        ligne = ajouter(reservation(org))

        assert crud.finaliser(ligne["request_id"], 420_000, StatutCout.FOURNI) is True

        relue = crud.obtenir_par_request_id(ligne["request_id"])
        assert relue["statut"] == "finalisee"
        assert relue["cost_usd_micros"] == 420_000
        assert relue["cout_statut"] == "fourni"
        assert relue["finalisee_at"] is not None

    def test_le_reglement_ne_s_applique_qu_une_fois(self, crud, ajouter):
        ligne = ajouter(reservation(identifiant()))
        assert crud.finaliser(ligne["request_id"], 420_000, StatutCout.FOURNI) is True
        assert crud.finaliser(ligne["request_id"], 999_000, StatutCout.FOURNI) is False
        assert crud.obtenir_par_request_id(ligne["request_id"])["cost_usd_micros"] == 420_000

    def test_cout_manquant_enregistre_sans_montant(self, crud, ajouter):
        ligne = ajouter(reservation(identifiant()))
        crud.finaliser(ligne["request_id"], None, StatutCout.MANQUANT)
        relue = crud.obtenir_par_request_id(ligne["request_id"])
        assert relue["cost_usd_micros"] is None
        assert relue["cout_statut"] == "manquant"

    def test_ligne_inconnue_renvoie_false(self, crud):
        assert crud.finaliser("video:inexistante", 1, StatutCout.FOURNI) is False

    def test_la_reservation_comptait_puis_le_cout_reel_prend_sa_place(self, crud, ajouter):
        org = identifiant()
        ligne = ajouter(reservation(org, reserved_usd_micros=1_000_000))
        avant = crud.totaux_organisme(org, DEBUT, FIN)
        assert (avant["reserve_micros"], avant["finalise_micros"]) == (1_000_000, 0)

        crud.finaliser(ligne["request_id"], 420_000, StatutCout.FOURNI)

        # La ligne n'est finalisée qu'à la date d'aujourd'hui : on regarde la période qui la contient.
        maintenant = datetime.now(timezone.utc)
        apres = crud.totaux_organisme(org, maintenant - timedelta(days=1), maintenant + timedelta(days=1))
        assert (apres["reserve_micros"], apres["finalise_micros"]) == (0, 420_000)


class TestLiberer:

    def test_la_reservation_liberee_ne_compte_plus(self, crud, ajouter):
        org = identifiant()
        ligne = ajouter(reservation(org))

        assert crud.liberer(ligne["request_id"]) is True

        relue = crud.obtenir_par_request_id(ligne["request_id"])
        assert relue["statut"] == "liberee"
        assert relue["liberee_at"] is not None
        totaux = crud.totaux_organisme(org, DEBUT, FIN)
        assert (totaux["reserve_micros"], totaux["finalise_micros"]) == (0, 0)

    def test_une_ligne_finalisee_ne_peut_plus_etre_liberee(self, crud, ajouter):
        ligne = ajouter(reservation(identifiant()))
        crud.finaliser(ligne["request_id"], 420_000, StatutCout.FOURNI)
        assert crud.liberer(ligne["request_id"]) is False
        assert crud.obtenir_par_request_id(ligne["request_id"])["statut"] == "finalisee"

    def test_une_ligne_liberee_ne_peut_plus_etre_finalisee(self, crud, ajouter):
        ligne = ajouter(reservation(identifiant()))
        crud.liberer(ligne["request_id"])
        assert crud.finaliser(ligne["request_id"], 420_000, StatutCout.FOURNI) is False


class TestReservationsOuvertes:

    def test_ne_renvoie_que_les_reservations_ouvertes_anterieures_a_la_limite(self, crud, ajouter):
        vieille = ajouter(reservation(identifiant(), created_at=datetime(2026, 10, 1, tzinfo=timezone.utc)))
        recente = ajouter(reservation(identifiant(), created_at=datetime(2026, 10, 20, tzinfo=timezone.utc)))
        reglee = ajouter(reservation(identifiant(), created_at=datetime(2026, 10, 2, tzinfo=timezone.utc)))
        crud.finaliser(reglee["request_id"], 1, StatutCout.FOURNI)

        limite = datetime(2026, 10, 10, tzinfo=timezone.utc)
        trouvees = {ligne["request_id"] for ligne in crud.reservations_ouvertes_avant(limite)}

        assert vieille["request_id"] in trouvees
        assert recente["request_id"] not in trouvees
        assert reglee["request_id"] not in trouvees

    def test_triees_de_la_plus_ancienne_a_la_plus_recente(self, crud, ajouter):
        a = ajouter(reservation(identifiant(), created_at=datetime(2026, 9, 3, tzinfo=timezone.utc)))
        b = ajouter(reservation(identifiant(), created_at=datetime(2026, 9, 1, tzinfo=timezone.utc)))
        limite = datetime(2026, 9, 10, tzinfo=timezone.utc)
        ordre = [ligne["request_id"] for ligne in crud.reservations_ouvertes_avant(limite)
                 if ligne["request_id"] in (a["request_id"], b["request_id"])]
        assert ordre == [b["request_id"], a["request_id"]]
