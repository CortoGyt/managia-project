"""
Test : MongoAccess.creer_index crée les index dont dépendent les performances et l'unicité des données,
et peut être rappelé sans créer de doublon.

- Contrôle de budget (consommation_db) : index composés sur le statut et le montant, pour que la somme du
  consommé et du réservé du mois se fasse dans l'index, sans lire les documents.
- Filtres fréquents (listes et calcul des droits) : group_db.membres, sessions_db.formateur_id,
  organization_id et group_id, users_db.organism_id.
- Unicité : organismes_db.org_code et preference_db.organism_id.
"""

import pytest

INDEX_ATTENDUS = (
    ("consommation_collection", [("organism_id", 1), ("statut", 1), ("finalisee_at", -1), ("cost_usd_micros", 1)]),
    ("consommation_collection", [("organism_id", 1), ("statut", 1), ("created_at", -1), ("reserved_usd_micros", 1)]),
    ("consommation_collection", [("user_email", 1), ("statut", 1), ("finalisee_at", -1), ("cost_usd_micros", 1)]),
    ("consommation_collection", [("user_email", 1), ("statut", 1), ("created_at", -1), ("reserved_usd_micros", 1)]),
    ("groupe_collection", [("membres", 1)]),
    ("sessions_collection", [("formateur_id", 1)]),
    ("sessions_collection", [("organization_id", 1)]),
    ("sessions_collection", [("group_id", 1)]),
    ("utilisateurs_collection", [("organism_id", 1)]),
)

INDEX_UNIQUES = (
    ("organismes_collection", [("org_code", 1)]),
    ("preference_collection", [("organism_id", 1)]),
)


def _index_sur(collection, cles):
    trouves = []
    for definition in collection.index_information().values():
        if definition["key"] == cles:
            trouves.append(definition)
    return trouves


@pytest.mark.parametrize("nom_collection, cles", INDEX_ATTENDUS)
def test_index_present(mongo_access, nom_collection, cles):
    mongo_access.creer_index()

    assert len(_index_sur(getattr(mongo_access, nom_collection), cles)) == 1


@pytest.mark.parametrize("nom_collection, cles", INDEX_UNIQUES)
def test_index_unique_present(mongo_access, nom_collection, cles):
    mongo_access.creer_index()

    trouves = _index_sur(getattr(mongo_access, nom_collection), cles)

    assert len(trouves) == 1
    assert trouves[0].get("unique") is True


def test_creer_index_rappele_ne_cree_pas_de_doublon(mongo_access):
    collections = []
    for nom_collection, _ in INDEX_ATTENDUS + INDEX_UNIQUES:
        if nom_collection not in collections:
            collections.append(nom_collection)
    mongo_access.creer_index()
    avant = {}
    for nom_collection in collections:
        avant[nom_collection] = len(getattr(mongo_access, nom_collection).index_information())

    mongo_access.creer_index()

    for nom_collection in collections:
        assert len(getattr(mongo_access, nom_collection).index_information()) == avant[nom_collection]
