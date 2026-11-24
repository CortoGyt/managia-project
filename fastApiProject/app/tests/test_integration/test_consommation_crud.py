"""Tests d'intégration du registre de consommation : écriture idempotente et totaux par période."""

import uuid
from datetime import datetime, timezone

import pytest
from app.crud.consommation_crud import ConsommationCRUD

DEBUT = datetime(2026, 10, 1, tzinfo=timezone.utc)
FIN = datetime(2026, 11, 1, tzinfo=timezone.utc)


def identifiant():
    return uuid.uuid4().hex


def ligne(organism_id, **surcharges):
    document = {
        "organism_id": organism_id,
        "user_email": f"{identifiant()}@example.com",
        "type": "text",
        "modelused": "gpt-4o-mini",
        "tokens_in": 10,
        "tokens_out": 5,
        "statut": "finalisee",
        "cout_statut": "fourni",
        "cost_usd_micros": 1000,
        "reserved_usd_micros": None,
        "request_id": identifiant(),
        "created_at": datetime(2026, 10, 10, tzinfo=timezone.utc),
        "finalisee_at": datetime(2026, 10, 10, tzinfo=timezone.utc),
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
        enregistree, cree = crud.ajouter(document)
        suivi_documents.suivre_document("consommation", enregistree["_id"])
        return enregistree, cree
    return _ajouter


class TestAjouter:

    def test_une_ligne_est_ecrite(self, crud, ajouter):
        organism_id = identifiant()
        enregistree, cree = ajouter(ligne(organism_id))

        assert cree is True
        assert crud.obtenir_par_request_id(enregistree["request_id"])["organism_id"] == organism_id

    def test_meme_request_id_ne_cree_pas_de_doublon(self, crud, ajouter, mongo_access):
        organism_id = identifiant()
        premiere, cree_1 = ajouter(ligne(organism_id, request_id="meme-cle-" + organism_id))
        seconde, cree_2 = ajouter(ligne(organism_id, request_id="meme-cle-" + organism_id, cost_usd_micros=9999))

        assert cree_1 is True
        assert cree_2 is False
        assert seconde["_id"] == premiere["_id"]
        assert seconde["cost_usd_micros"] == 1000
        assert mongo_access.consommation_collection.count_documents({"organism_id": organism_id}) == 1


class TestTotauxOrganisme:

    def test_organisme_sans_ligne_vaut_zero(self, crud):
        assert crud.totaux_organisme(identifiant(), DEBUT, FIN) == {
            "finalise_micros": 0, "reserve_micros": 0, "lignes_sans_cout": 0,
        }

    def test_somme_des_lignes_finalisees(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(organism_id, cost_usd_micros=1000))
        ajouter(ligne(organism_id, cost_usd_micros=2500))

        assert crud.totaux_organisme(organism_id, DEBUT, FIN)["finalise_micros"] == 3500

    def test_un_autre_organisme_n_est_pas_compte(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(organism_id, cost_usd_micros=1000))
        ajouter(ligne(identifiant(), cost_usd_micros=777_000))

        assert crud.totaux_organisme(organism_id, DEBUT, FIN)["finalise_micros"] == 1000

    def test_la_periode_se_mesure_a_la_date_de_finalisation(self, crud, ajouter):
        organism_id = identifiant()
        # Créée en septembre mais finalisée en octobre : compte en octobre
        ajouter(ligne(
            organism_id, cost_usd_micros=4000,
            created_at=datetime(2026, 9, 30, 23, 55, tzinfo=timezone.utc),
            finalisee_at=datetime(2026, 10, 1, 0, 5, tzinfo=timezone.utc),
        ))
        # Finalisée en novembre : ne compte pas en octobre
        ajouter(ligne(
            organism_id, cost_usd_micros=9000,
            finalisee_at=datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc),
        ))

        assert crud.totaux_organisme(organism_id, DEBUT, FIN)["finalise_micros"] == 4000

    def test_bornes_debut_inclus_fin_exclue(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(organism_id, cost_usd_micros=1, finalisee_at=DEBUT))
        ajouter(ligne(organism_id, cost_usd_micros=10, finalisee_at=FIN))

        assert crud.totaux_organisme(organism_id, DEBUT, FIN)["finalise_micros"] == 1

    def test_une_reservation_ouverte_compte_a_part(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(organism_id, cost_usd_micros=1000))
        ajouter(ligne(
            organism_id, type="video", statut="reservee", cost_usd_micros=None,
            reserved_usd_micros=500_000, finalisee_at=None,
        ))

        totaux = crud.totaux_organisme(organism_id, DEBUT, FIN)
        assert totaux["finalise_micros"] == 1000
        assert totaux["reserve_micros"] == 500_000

    def test_une_reservation_ouverte_d_un_mois_precedent_compte_encore(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(
            organism_id, type="video", statut="reservee", cost_usd_micros=None,
            reserved_usd_micros=300_000, finalisee_at=None,
            created_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
        ))

        assert crud.totaux_organisme(organism_id, DEBUT, FIN)["reserve_micros"] == 300_000

    def test_une_ligne_liberee_ne_compte_pas(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(
            organism_id, type="video", statut="liberee", cost_usd_micros=None,
            reserved_usd_micros=500_000, finalisee_at=None,
        ))

        assert crud.totaux_organisme(organism_id, DEBUT, FIN) == {
            "finalise_micros": 0, "reserve_micros": 0, "lignes_sans_cout": 0,
        }

    def test_les_lignes_sans_cout_sont_comptees(self, crud, ajouter):
        organism_id = identifiant()
        ajouter(ligne(organism_id, cout_statut="manquant", cost_usd_micros=None))
        ajouter(ligne(organism_id, cost_usd_micros=1000))

        totaux = crud.totaux_organisme(organism_id, DEBUT, FIN)
        assert totaux["lignes_sans_cout"] == 1
        assert totaux["finalise_micros"] == 1000


class TestTotauxUtilisateur:

    def test_somme_par_utilisateur(self, crud, ajouter):
        organism_id = identifiant()
        email = f"{identifiant()}@example.com"
        ajouter(ligne(organism_id, user_email=email, cost_usd_micros=1200))
        ajouter(ligne(organism_id, user_email=email, cost_usd_micros=800))
        ajouter(ligne(organism_id, cost_usd_micros=99_000))

        assert crud.totaux_utilisateur(email, DEBUT, FIN)["finalise_micros"] == 2000
