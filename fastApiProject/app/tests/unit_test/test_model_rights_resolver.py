"""
Unit Tests for Model Rights Resolver

Tests cover:
- Pure overlap logic (no DB calls)
- Rights resolution with mocked DB
- Edge cases: no overlap, partial overlap, full containment, adjacent sessions, instant sessions
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock, patch
from bson import ObjectId

# Import resolver functions
from app.services.model_rights_resolver import (
    sessions_overlapping_pure,
    resolve_model_rights
)

# Mark all tests as unit tests (no DB required)
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


class TestSessionsOverlappingPure:
    """Test pure overlap logic (no DB calls, no fixtures needed)"""

    def test_no_overlap(self):
        """Sessions completely before or after timestamp should not overlap"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 11, 0, 0),
                "_id": "session1"
            },
            {
                "start_time": datetime(2026, 7, 15, 13, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session2"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert overlapping == []

    def test_single_overlapping_session(self):
        """Session containing the timestamp should overlap"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert len(overlapping) == 1
        assert overlapping[0]["_id"] == "session1"

    def test_partial_overlap(self):
        """Session starting before and ending after timestamp"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 11, 30, 0),
                "end_time": datetime(2026, 7, 15, 12, 30, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert len(overlapping) == 1

    def test_full_containment(self):
        """Timestamp exactly at session start (inclusive)"""
        timestamp = datetime(2026, 7, 15, 10, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert len(overlapping) == 1

    def test_timestamp_at_end_excluded(self):
        """Timestamp exactly at session end should NOT overlap (closed-open: [start, end))"""
        timestamp = datetime(2026, 7, 15, 14, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert overlapping == []

    def test_back_to_back_sessions(self):
        """Two adjacent sessions (end of A == start of B) should not overlap at junction"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)  # End of first session

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 12, 0, 0),
                "_id": "session1"
            },
            {
                "start_time": datetime(2026, 7, 15, 12, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session2"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        # Timestamp 12:00 is:
        # - NOT in [10:00, 12:00) (end is excluded)
        # - IS in [12:00, 14:00) (start is included)
        assert len(overlapping) == 1
        assert overlapping[0]["_id"] == "session2"

    def test_zero_duration_session(self):
        """Instant session (start == end, edge case) should handle gracefully"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 12, 0, 0),
                "end_time": datetime(2026, 7, 15, 12, 0, 0),
                "_id": "session_instant"
            }
        ]

        # [12:00, 12:00) is an empty interval, nothing can overlap
        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert overlapping == []

    def test_multiple_overlapping_sessions(self):
        """Multiple sessions overlapping at same timestamp"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 13, 0, 0),
                "_id": "session1"
            },
            {
                "start_time": datetime(2026, 7, 15, 11, 0, 0),
                "end_time": datetime(2026, 7, 15, 12, 30, 0),
                "_id": "session2"
            },
            {
                "start_time": datetime(2026, 7, 15, 12, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session3"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert len(overlapping) == 3
        session_ids = {s["_id"] for s in overlapping}
        assert session_ids == {"session1", "session2", "session3"}

    def test_missing_time_fields(self):
        """Sessions without start_time or end_time should be skipped"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "_id": "session_no_end"
                # Missing end_time
            },
            {
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session_no_start"
                # Missing start_time
            },
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session_complete"
            }
        ]

        overlapping = sessions_overlapping_pure(timestamp, sessions)
        assert len(overlapping) == 1
        assert overlapping[0]["_id"] == "session_complete"

    def test_empty_session_list(self):
        """Empty session list should return empty overlapping"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)
        overlapping = sessions_overlapping_pure(timestamp, [])
        assert overlapping == []


class TestResolveModelRights:
    """Test rights resolution with mocked DB"""

    @pytest.fixture
    def mock_db_client(self):
        """Create a mock MongoDB client that supports __getitem__"""
        return MagicMock()

    @pytest.fixture
    def mock_groups_col(self):
        """Create a mock groups collection"""
        col = Mock()
        return col

    @pytest.fixture
    def mock_sessions_col(self):
        """Create a mock sessions collection"""
        col = Mock()
        return col

    def test_no_overlapping_sessions(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """User with no overlapping sessions resolves to empty set"""
        user_id = "user1"
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        # All sessions are before or after timestamp
        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": ObjectId(),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 11, 0, 0),
                "model_allocation": ["model1", "model2"]
            }
        ]

        mock_sessions_col.find.return_value = all_sessions
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == set()

    def test_user_not_in_group(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """User in overlapping session but not in group => resolves to empty set"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model1", "model2"]
            }
        ]

        # Group exists but user is not a member
        group_doc = {
            "_id": group_id,
            "membres": ["user2", "user3"]  # user1 not here
        }

        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.return_value = group_doc
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == set()

    def test_single_overlapping_session(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """User in one overlapping session with model allocation"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model1", "model2"]
            }
        ]

        group_doc = {
            "_id": group_id,
            "membres": ["user1", "user2"]
        }

        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.return_value = group_doc
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == {"model1", "model2"}

    def test_multiple_overlapping_sessions_union(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """Multiple overlapping sessions: cumulative union of model_allocation"""
        user_id = "user1"
        group_id_1 = ObjectId()
        group_id_2 = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id_1),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model1", "model2"]
            },
            {
                "_id": ObjectId(),
                "group_id": str(group_id_2),
                "start_time": datetime(2026, 7, 15, 11, 0, 0),
                "end_time": datetime(2026, 7, 15, 13, 0, 0),
                "model_allocation": ["model2", "model3"]
            }
        ]

        group_doc_1 = {"_id": group_id_1, "membres": ["user1"]}
        group_doc_2 = {"_id": group_id_2, "membres": ["user1"]}

        # Mock groups_col.find_one to return correct group for each call
        def mock_find_one(query):
            group_id = query.get("_id")
            if group_id == group_id_1:
                return group_doc_1
            elif group_id == group_id_2:
                return group_doc_2
            return None

        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.side_effect = mock_find_one
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        # Union: {model1, model2} ∪ {model2, model3} = {model1, model2, model3}
        assert result == {"model1", "model2", "model3"}

    def test_overlapping_with_empty_model_allocation(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """Session overlapping but with empty model_allocation list"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": []  # Empty
            }
        ]

        group_doc = {"_id": group_id, "membres": ["user1"]}

        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.return_value = group_doc
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == set()

    def test_user_across_multiple_groups(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """User member of multiple groups with overlapping sessions"""
        user_id = "user1"
        group_id_1 = ObjectId()
        group_id_2 = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id_1),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model_a"]
            },
            {
                "_id": ObjectId(),
                "group_id": str(group_id_2),
                "start_time": datetime(2026, 7, 15, 11, 0, 0),
                "end_time": datetime(2026, 7, 15, 13, 0, 0),
                "model_allocation": ["model_b"]
            }
        ]

        group_doc_1 = {"_id": group_id_1, "membres": ["user1", "user2"]}
        group_doc_2 = {"_id": group_id_2, "membres": ["user1", "user3"]}

        def mock_find_one(query):
            group_id = query.get("_id")
            if group_id == group_id_1:
                return group_doc_1
            elif group_id == group_id_2:
                return group_doc_2
            return None

        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.side_effect = mock_find_one
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == {"model_a", "model_b"}

    def test_group_not_found(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """Session references non-existent group => skip that session"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model1"]
            }
        ]

        # Group doesn't exist
        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.return_value = None
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == set()

    def test_model_allocation_as_none(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """Session with model_allocation=None (defensive coding)"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": None
            }
        ]

        group_doc = {"_id": group_id, "membres": ["user1"]}

        mock_sessions_col.find.return_value = all_sessions
        mock_groups_col.find_one.return_value = group_doc
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == set()

    def test_no_sessions_in_db(self, mock_db_client, mock_sessions_col, mock_groups_col):
        """Empty sessions collection"""
        user_id = "user1"
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        mock_sessions_col.find.return_value = []
        mock_db_client.__getitem__.side_effect = lambda x: mock_sessions_col if x == "sessions_db" else mock_groups_col

        result = resolve_model_rights(user_id, timestamp, mock_db_client)
        assert result == set()


@pytest.mark.unit
class TestGroupModelsByType:
    """Unit tests for the group_models_by_type() pure function (no DB calls, no fixtures)"""

    def test_group_models_by_type_normal_grouping(self):
        """Test grouping with models of different types."""
        from app.api.endpoints.sessions import group_models_by_type

        enriched_models = [
            {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"},
            {"model_id": "mistral-small", "type": "text", "display_name": "Mistral Small"},
            {"model_id": "dall-e-3", "type": "image", "display_name": "DALL-E 3"},
            {"model_id": "amazon-nova-reel-1-0", "type": "video", "display_name": "Amazon Nova Reel 1.0"}
        ]

        result = group_models_by_type(enriched_models)

        assert "text" in result
        assert "image" in result
        assert "video" in result
        assert len(result["text"]) == 2
        assert len(result["image"]) == 1
        assert len(result["video"]) == 1
        assert result["text"][0]["model_id"] == "gpt-4o-mini"
        assert result["image"][0]["model_id"] == "dall-e-3"

    def test_group_models_by_type_empty_input(self):
        """Test that empty input returns empty dict."""
        from app.api.endpoints.sessions import group_models_by_type

        result = group_models_by_type([])

        assert result == {}
        assert isinstance(result, dict)

    def test_group_models_by_type_single_type(self):
        """Test input with only one type returns single-key dict."""
        from app.api.endpoints.sessions import group_models_by_type

        enriched_models = [
            {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"},
            {"model_id": "mistral-small", "type": "text", "display_name": "Mistral Small"}
        ]

        result = group_models_by_type(enriched_models)

        assert len(result) == 1
        assert "text" in result
        assert len(result["text"]) == 2

    def test_group_models_by_type_omits_empty_types(self):
        """Test that types with no models are omitted from result."""
        from app.api.endpoints.sessions import group_models_by_type

        enriched_models = [
            {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"},
            {"model_id": "dall-e-3", "type": "image", "display_name": "DALL-E 3"}
        ]

        result = group_models_by_type(enriched_models)

        # Result should have text and image, but NOT video
        assert "text" in result
        assert "image" in result
        assert "video" not in result
        assert len(result) == 2
