"""Tests des agrégations du registre utilisées par la facturation mensuelle (avec une base simulée)."""

import uuid
from datetime import datetime, timezone

import pytest
from app.crud.consommation_crud import ConsommationCRUD
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)

USD = 1_000_000
DEBUT = datetime(2026, 10, 1, tzinfo=timezone.utc)
FIN = datetime(2026, 11, 1, tzinfo=timezone.utc)
ORG = "org-facturation-test"
AUTRE_ORG = "autre-org-facturation-test"


def semer(
    mongo_access,
    organism_id,
    modele,
    finalisee_at,
    micros=USD,
    type_ligne=TypeConsommation.TEXT,
    statut=StatutConsommation.FINALISEE,
    cout_statut=StatutCout.FOURNI,
):
    reservee = None
    finalisee = None
    liberee = None
    cout = micros
    if statut == StatutConsommation.RESERVEE:
        reservee = micros
        cout = None
    elif statut == StatutConsommation.LIBEREE:
        liberee = finalisee_at
        cout = None
    else:
        finalisee = finalisee_at
    if cout_statut == StatutCout.MANQUANT:
        cout = None
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(
            organism_id=organism_id,
            user_email="test_facturation@example.com",
            type=type_ligne,
            modelused=modele,
            tokens_in=100,
            tokens_out=50,
            statut=statut,
            cout_statut=cout_statut,
            cost_usd_micros=cout,
            reserved_usd_micros=reservee,
            request_id=uuid.uuid4().hex,
            created_at=finalisee_at,
            finalisee_at=finalisee,
            liberee_at=liberee,
        ).model_dump()
    )


@pytest.fixture
def registre(mongo_access):
    collection = mongo_access.consommation_collection
    filtre = {"user_email": "test_facturation@example.com"}
    collection.delete_many(filtre)
    yield mongo_access
    collection.delete_many(filtre)


def pour_org(groupes, organism_id):
    resultat = []
    for element in groupes:
        if element["organism_id"] == organism_id:
            resultat.append(element)
    return resultat


class TestAgregerPourFacturation:
    def test_regroupe_par_modele_et_somme(self, registre):
        semer(registre, ORG, "gpt-4", datetime(2026, 10, 3, tzinfo=timezone.utc), 2 * USD)
        semer(registre, ORG, "gpt-4", datetime(2026, 10, 20, tzinfo=timezone.utc), 3 * USD)
        semer(registre, ORG, "dall-e", datetime(2026, 10, 5, tzinfo=timezone.utc), USD, TypeConsommation.IMAGE)

        groupes = pour_org(ConsommationCRUD().agreger_pour_facturation(DEBUT, FIN), ORG)

        par_modele = {}
        for element in groupes:
            par_modele[element["modelused"]] = element
        assert par_modele["gpt-4"]["cost_usd_micros"] == 5 * USD
        assert par_modele["gpt-4"]["appels"] == 2
        assert par_modele["gpt-4"]["tokens_in"] == 200
        assert par_modele["gpt-4"]["tokens_out"] == 100
        assert par_modele["dall-e"]["type"] == "image"

    def test_borne_de_debut_incluse_et_borne_de_fin_exclue(self, registre):
        semer(registre, ORG, "au-debut", DEBUT)
        semer(registre, ORG, "a-la-fin", FIN)
        semer(registre, ORG, "avant", datetime(2026, 9, 30, 23, 59, tzinfo=timezone.utc))

        groupes = pour_org(ConsommationCRUD().agreger_pour_facturation(DEBUT, FIN), ORG)

        modeles = []
        for element in groupes:
            modeles.append(element["modelused"])
        assert modeles == ["au-debut"]

    def test_reservations_et_lignes_liberees_exclues(self, registre):
        semer(registre, ORG, "en-cours", datetime(2026, 10, 3, tzinfo=timezone.utc), statut=StatutConsommation.RESERVEE)
        semer(registre, ORG, "echec", datetime(2026, 10, 3, tzinfo=timezone.utc), statut=StatutConsommation.LIBEREE)

        groupes = pour_org(ConsommationCRUD().agreger_pour_facturation(DEBUT, FIN), ORG)

        assert groupes == []

    def test_lignes_sans_organisme_exclues(self, registre):
        semer(registre, None, "sans-organisme", datetime(2026, 10, 3, tzinfo=timezone.utc))

        groupes = ConsommationCRUD().agreger_pour_facturation(DEBUT, FIN)

        for element in groupes:
            assert element["organism_id"] is not None

    def test_compte_les_lignes_au_cout_manquant(self, registre):
        semer(registre, ORG, "gpt-4", datetime(2026, 10, 3, tzinfo=timezone.utc), USD)
        semer(
            registre,
            ORG,
            "gpt-4",
            datetime(2026, 10, 4, tzinfo=timezone.utc),
            0,
            cout_statut=StatutCout.MANQUANT,
        )

        groupes = pour_org(ConsommationCRUD().agreger_pour_facturation(DEBUT, FIN), ORG)

        assert groupes[0]["appels"] == 2
        assert groupes[0]["lignes_sans_cout"] == 1
        assert groupes[0]["cost_usd_micros"] == USD

    def test_organismes_separes(self, registre):
        semer(registre, ORG, "gpt-4", datetime(2026, 10, 3, tzinfo=timezone.utc), USD)
        semer(registre, AUTRE_ORG, "gpt-4", datetime(2026, 10, 3, tzinfo=timezone.utc), 4 * USD)

        groupes = ConsommationCRUD().agreger_pour_facturation(DEBUT, FIN)

        assert pour_org(groupes, ORG)[0]["cost_usd_micros"] == USD
        assert pour_org(groupes, AUTRE_ORG)[0]["cost_usd_micros"] == 4 * USD


class TestReservationsOuvertes:
    def test_compte_par_organisme(self, registre):
        semer(registre, ORG, "v1", datetime(2026, 10, 30, tzinfo=timezone.utc), statut=StatutConsommation.RESERVEE)
        semer(registre, ORG, "v2", datetime(2026, 10, 31, tzinfo=timezone.utc), statut=StatutConsommation.RESERVEE)
        semer(registre, AUTRE_ORG, "v3", datetime(2026, 10, 31, tzinfo=timezone.utc), statut=StatutConsommation.RESERVEE)
        semer(registre, ORG, "apres", datetime(2026, 11, 2, tzinfo=timezone.utc), statut=StatutConsommation.RESERVEE)

        resultat = ConsommationCRUD().reservations_ouvertes_par_organisme(FIN)

        assert resultat[ORG] == 2
        assert resultat[AUTRE_ORG] == 1
