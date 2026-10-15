"""Test d'intégration : la page de consommation d'un Formateur n'est plus vide (elle contient au moins ses propres appels)."""

import uuid
from datetime import datetime, timezone

import pytest
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)

from fastApiProject.app.tests.conftest import ID_ORG_TEST

ORG = str(ID_ORG_TEST)
EMAIL_FORMATEUR = "test.formateur@test.com"
EMAIL_ETRANGER = "inconnu.usage.formateur@test.com"
USD = 1_000_000
ID_DOC_GLOBAL = "global"


@pytest.fixture(autouse=True)
def etat_propre(mongo_access):
    registre = mongo_access.consommation_collection
    reglages = mongo_access.reglages_collection
    sauvegarde = reglages.find_one({"_id": ID_DOC_GLOBAL})
    filtre = {"user_email": {"$in": [EMAIL_FORMATEUR, EMAIL_ETRANGER]}}
    registre.delete_many(filtre)
    reglages.delete_many({"_id": ID_DOC_GLOBAL})
    reglages.insert_one({"_id": ID_DOC_GLOBAL, "taux_usd_eur_micros": USD, "marge_bp": 0})
    yield
    registre.delete_many(filtre)
    reglages.delete_many({"_id": ID_DOC_GLOBAL})
    if sauvegarde is not None:
        reglages.insert_one(sauvegarde)


def semer(mongo_access, email, micros_usd):
    maintenant = datetime.now(timezone.utc)
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(
            organism_id=ORG,
            user_email=email,
            type=TypeConsommation.TEXT,
            modelused="gpt-4o-mini",
            tokens_in=10,
            tokens_out=5,
            statut=StatutConsommation.FINALISEE,
            cout_statut=StatutCout.FOURNI,
            cost_usd_micros=micros_usd,
            request_id=uuid.uuid4().hex,
            created_at=maintenant,
            finalisee_at=maintenant,
        ).model_dump()
    )


def test_le_formateur_voit_ses_propres_appels_mais_pas_ceux_d_un_inconnu(client, login_tokens, mongo_access):
    token = login_tokens["formateur"]
    assert token, "Jeton du formateur non disponible"
    semer(mongo_access, EMAIL_FORMATEUR, 2 * USD)
    semer(mongo_access, EMAIL_ETRANGER, 9 * USD)

    reponse = client.get("/usage/hierarchy", headers={"Authorization": f"Bearer {token}"})

    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    emails = set()
    for item in corps["details"]:
        emails.add(item["user_email"])
    assert EMAIL_FORMATEUR in emails
    assert EMAIL_ETRANGER not in emails
    assert corps["access_level"] == "group"
