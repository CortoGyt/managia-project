"""
Test : MongoAccess.create_indexes crée à lui seul les index uniques qui étaient
aussi créés, en double, par les deux scripts d'index appelés dans lifespan au démarrage.

- organismes_db.org_code : index unique « unique_org_code » ;
- preference_db.organism_id : index unique.
"""


class TestIndexUniquesDuDemarrage:
    def test_index_unique_sur_org_code(self, mongo_access):
        mongo_access.create_indexes()

        index = mongo_access.organismes_collection.index_information()

        assert "unique_org_code" in index
        assert index["unique_org_code"]["key"] == [("org_code", 1)]
        assert index["unique_org_code"]["unique"] is True

    def test_index_unique_sur_organism_id_des_preferences(self, mongo_access):
        mongo_access.create_indexes()

        index = mongo_access.preference_collection.index_information()

        sur_organism_id = [i for i in index.values() if i["key"] == [("organism_id", 1)]]
        assert len(sur_organism_id) == 1
        assert sur_organism_id[0].get("unique") is True
