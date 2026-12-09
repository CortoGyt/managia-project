"""
Test : MongoAccess.creer_index crée les index du contrôle de budget sur consommation_db.

Le contrôle de budget (verifier_budget) additionne à chaque génération le consommé et le réservé du mois,
pour l'utilisateur et pour son organisme. Ces index portent le statut (les réservations ouvertes ne lisent
plus tout l'historique) et le montant (la somme se fait dans l'index, sans lire les documents).
Mesuré au test de charge du 09/12/2026 : 13 412 lignes, réservé de l'organisme 30,6 → 6,1 ms,
consommé de l'organisme 32 → 14,3 ms.
"""

import pytest

INDEX_ATTENDUS = (
    [("organism_id", 1), ("statut", 1), ("finalisee_at", -1), ("cost_usd_micros", 1)],
    [("organism_id", 1), ("statut", 1), ("created_at", -1), ("reserved_usd_micros", 1)],
    [("user_email", 1), ("statut", 1), ("finalisee_at", -1), ("cost_usd_micros", 1)],
    [("user_email", 1), ("statut", 1), ("created_at", -1), ("reserved_usd_micros", 1)],
)


def _cles_des_index(collection):
    return [definition["key"] for definition in collection.index_information().values()]


@pytest.mark.parametrize("cles", INDEX_ATTENDUS)
def test_index_du_controle_de_budget_present(mongo_access, cles):
    mongo_access.creer_index()

    assert cles in _cles_des_index(mongo_access.consommation_collection)


def test_creer_index_rappele_ne_duplique_pas_les_index_du_budget(mongo_access):
    mongo_access.creer_index()
    avant = len(mongo_access.consommation_collection.index_information())

    mongo_access.creer_index()

    assert len(mongo_access.consommation_collection.index_information()) == avant
