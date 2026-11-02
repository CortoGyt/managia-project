"""
Test : MongoAccess.create_indexes crée un index simple sur chaque champ filtré à chaque liste et à chaque calcul
de droits (visibilité des groupes, des sessions et des utilisateurs), et peut être rappelé sans effet de bord.

- group_db.membres (tableau, donc index multi-clé) ;
- sessions_db.formateur_id ;
- sessions_db.organization_id ;
- sessions_db.group_id ;
- users_db.organism_id.
"""

import pytest

INDEX_ATTENDUS = (
    ("group_collection", [("membres", 1)]),
    ("sessions_collection", [("formateur_id", 1)]),
    ("sessions_collection", [("organization_id", 1)]),
    ("sessions_collection", [("group_id", 1)]),
    ("users_collection", [("organism_id", 1)]),
)


def _cles_des_index(collection):
    cles_existantes = []
    for definition in collection.index_information().values():
        cles_existantes.append(definition["key"])
    return cles_existantes


@pytest.mark.parametrize("nom_collection, cles", INDEX_ATTENDUS)
def test_index_present_apres_create_indexes(mongo_access, nom_collection, cles):
    mongo_access.create_indexes()

    collection = getattr(mongo_access, nom_collection)

    assert cles in _cles_des_index(collection)


def test_create_indexes_rappele_ne_cree_pas_de_doublon(mongo_access):
    mongo_access.create_indexes()
    avant = {}
    for nom_collection, _ in INDEX_ATTENDUS:
        avant[nom_collection] = len(getattr(mongo_access, nom_collection).index_information())

    mongo_access.create_indexes()

    for nom_collection, _ in INDEX_ATTENDUS:
        assert len(getattr(mongo_access, nom_collection).index_information()) == avant[nom_collection]
