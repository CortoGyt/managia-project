"""
Tests de la couche de cache pour la fonctionnalité des préférences.
Teste la mise en cache Redis des modèles autorisés.
"""

from unittest.mock import MagicMock, patch

import pytest

from fastApiProject.app.core.cache import cache


@pytest.mark.preferences
class TestPreferencesCache:
    """Suite de tests pour les opérations de cache des préférences."""

    def test_cache_set_and_get(self, test_org_id):
        """Test d'écriture et de lecture du cache."""
        models = ["mistral-small", "gpt-4o-mini", "dall-e-3"]

        # Simule Redis pour qu'il fonctionne réellement
        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'["mistral-small", "gpt-4o-mini", "dall-e-3"]')

            cache.set_allowed_models(test_org_id, models)
            result = cache.get_allowed_models(test_org_id)

            assert result == models

    def test_cache_miss_returns_none(self, test_org_id):
        """Test qu'une absence en cache renvoie None."""
        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.get = MagicMock(return_value=None)
            cache.invalidate(test_org_id)
            result = cache.get_allowed_models(test_org_id)

            assert result is None

    def test_cache_invalidate(self, test_org_id):
        """Test de l'invalidation du cache."""
        models = ["mistral-small", "gpt-4o-mini"]

        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'["mistral-small", "gpt-4o-mini"]')
            mock_redis.delete = MagicMock()

            cache.set_allowed_models(test_org_id, models)

            # Vérifie que c'est bien en cache
            assert cache.get_allowed_models(test_org_id) == models

            # Invalidation
            mock_redis.get = MagicMock(return_value=None)
            cache.invalidate(test_org_id)
            assert cache.get_allowed_models(test_org_id) is None

    def test_cache_with_empty_models_list(self, test_org_id):
        """Test du cache avec une liste de modèles vide."""
        models = []

        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'[]')
            cache.set_allowed_models(test_org_id, models)
            result = cache.get_allowed_models(test_org_id)

            assert result == []
