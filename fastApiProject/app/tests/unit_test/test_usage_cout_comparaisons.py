"""Tests : le coût d'une comparaison compte dans la consommation, le plafond mensuel et les statistiques.

Une comparaison est stockée dans la collection des prompts avec « total_cost » (somme des deux modèles
appelés) et sans champ « cost ». Avant le correctif, son coût comptait pour 0 partout.
"""

import asyncio
from datetime import datetime, timezone

from app.crud.usage_crud import UsageCRUD, cout_du_document
from app.services.stats_service import StatsService
from bson import ObjectId

EMAIL = "cout.comparaison@example.com"


def inserer_prompt(mongo_access, doc_tracker, **champs):
    document = {"_id": ObjectId(), "user_email": EMAIL, "created_at": datetime.now(timezone.utc)}
    document.update(champs)
    mongo_access.prompt_db.insert_one(document)
    doc_tracker.track("prompt", document["_id"])
    return document


class TestCoutDuDocument:

    def test_cout_d_un_prompt_est_son_champ_cost(self):
        assert cout_du_document({"cost": 0.25}) == 0.25

    def test_cout_d_une_comparaison_est_son_champ_total_cost(self):
        assert cout_du_document({"type": "comparison", "total_cost": 0.75}) == 0.75

    def test_cout_zero_explicite_n_est_pas_remplace(self):
        assert cout_du_document({"cost": 0.0, "total_cost": 5.0}) == 0.0

    def test_document_sans_cout_vaut_zero(self):
        assert cout_du_document({}) == 0.0


class TestComparaisonDansLaConsommation:

    def test_la_consommation_du_mois_compte_la_comparaison(self, mongo_access, doc_tracker):
        inserer_prompt(mongo_access, doc_tracker, modelused="gpt-4o-mini", cost=0.5, tokens_in=10, tokens_out=5)
        inserer_prompt(
            mongo_access, doc_tracker,
            type="comparison", total_cost=1.5, tokens_in=10,
            responses=[{"model_id": "a", "cost": 1.0}, {"model_id": "b", "cost": 0.5}],
        )

        usage = asyncio.run(UsageCRUD().get_current_month_usage(EMAIL))

        assert usage["total_requests"] == 2
        assert usage["total_cost"] == 2.0

    def test_la_consommation_globale_compte_la_comparaison(self, mongo_access, doc_tracker):
        inserer_prompt(mongo_access, doc_tracker, modelused="gpt-4o-mini", cost=0.5, tokens_in=10, tokens_out=5)
        inserer_prompt(mongo_access, doc_tracker, type="comparison", total_cost=1.5, tokens_in=10)

        usage = asyncio.run(UsageCRUD().get_all_user_usage(EMAIL))

        assert usage["total_cost"] == 2.0

    def test_les_statistiques_comptent_la_comparaison(self, mongo_access, doc_tracker):
        inserer_prompt(mongo_access, doc_tracker, modelused="gpt-4o-mini", cost=0.5, tokens_in=10, tokens_out=5)
        inserer_prompt(mongo_access, doc_tracker, type="comparison", total_cost=1.5, tokens_in=10)

        lignes = asyncio.run(StatsService().get_global_usage(EMAIL))

        cout_par_modele = {}
        for ligne in lignes:
            cout_par_modele[ligne["model"]] = ligne["total_cost"]
        assert cout_par_modele == {"gpt-4o-mini": 0.5, "comparaison": 1.5}
