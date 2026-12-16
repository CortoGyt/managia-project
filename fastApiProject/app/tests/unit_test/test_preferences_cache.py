"""
Tests du cache Redis des modèles autorisés par organisme (core/cache.py).

Le client Redis est remplacé par un MagicMock : on vérifie les appels réellement faits à Redis
(clé, valeur JSON, durée de vie) et la relecture de ce qu'il renvoie.
"""

from unittest.mock import MagicMock, patch

import pytest
from app.core.cache import cache


@pytest.fixture
def faux_redis():
    with patch.object(cache, "redis_client", MagicMock()) as client:
        yield client


@pytest.mark.preferences
class TestCacheDesPreferences:

    def test_ecriture_avec_cle_json_et_duree_de_vie(self, faux_redis, id_organisme_de_test):
        cache.definir_modeles_autorises(id_organisme_de_test, ["mistral-small", "gpt-4o-mini"])

        faux_redis.set.assert_called_once_with(
            f"prefs:{id_organisme_de_test}", '["mistral-small", "gpt-4o-mini"]', ex=600
        )

    def test_lecture_relit_la_liste_en_cache(self, faux_redis, id_organisme_de_test):
        faux_redis.get.return_value = '["mistral-small", "gpt-4o-mini"]'

        assert cache.obtenir_modeles_autorises(id_organisme_de_test) == ["mistral-small", "gpt-4o-mini"]
        faux_redis.get.assert_called_once_with(f"prefs:{id_organisme_de_test}")

    def test_absence_en_cache_renvoie_none(self, faux_redis, id_organisme_de_test):
        faux_redis.get.return_value = None

        assert cache.obtenir_modeles_autorises(id_organisme_de_test) is None

    def test_invalidation_supprime_la_cle(self, faux_redis, id_organisme_de_test):
        cache.invalider(id_organisme_de_test)

        faux_redis.delete.assert_called_once_with(f"prefs:{id_organisme_de_test}")

    def test_une_liste_vide_en_cache_n_est_pas_une_absence(self, faux_redis, id_organisme_de_test):
        faux_redis.get.return_value = "[]"

        assert cache.obtenir_modeles_autorises(id_organisme_de_test) == []
