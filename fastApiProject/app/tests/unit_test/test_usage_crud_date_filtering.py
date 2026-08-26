"""
Unit tests for date filtering in usage_crud._get_combined_usage().

Tests the extended _get_combined_usage() method with optional period_start/period_end
DATETIME parameters to verify correct filtering by created_at field.
"""

import pytest
from datetime import datetime, date
from bson import ObjectId
from app.crud.usage_crud import UsageCRUD


@pytest.mark.usage
class TestUsageCRUDDateFiltering:
    """Tests for date range filtering in _get_combined_usage()."""

    def test_get_combined_usage_without_date_filter_returns_all(self, mongo_access, doc_tracker):
        """Without date parameters, should return all usage records for the user."""
        crud = UsageCRUD()

        user_email = "test_no_filter@example.com"

        # Create usage records across multiple months
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "tokens_out": 50, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "tokens_out": 25, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "dall-e", "cost": 2.0, "tokens_in": 100, "tokens_out": 0, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Query without date filter
        combined = crud._get_combined_usage([user_email])

        # Should return all 3 records
        assert len(combined) == 3
        costs = sorted([item["cost"] for item in combined])
        assert costs == [0.5, 1.0, 2.0]

    def test_get_combined_usage_with_period_start_filters_correctly(self, mongo_access, doc_tracker):
        """With period_start, should only return records >= period_start."""
        crud = UsageCRUD()

        user_email = "test_period_start@example.com"

        # Create usage records across multiple months
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.5, "tokens_in": 80, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Query with period_start = March 1
        period_start = datetime(2026, 3, 1)
        combined = crud._get_combined_usage([user_email], period_start=period_start)

        # Should return 2 records (March and August, but not January)
        assert len(combined) == 2
        costs = sorted([item["cost"] for item in combined])
        assert costs == [0.5, 1.5]

    def test_get_combined_usage_with_period_end_filters_correctly(self, mongo_access, doc_tracker):
        """With period_end, should only return records < period_end (exclusive)."""
        crud = UsageCRUD()

        user_email = "test_period_end@example.com"

        # Create usage records
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.5, "tokens_in": 80, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Query with period_end = August 1 (exclusive, so Aug 20 should NOT be included)
        period_end = datetime(2026, 8, 1)
        combined = crud._get_combined_usage([user_email], period_end=period_end)

        # Should return 2 records (January and March, but not August)
        assert len(combined) == 2
        costs = sorted([item["cost"] for item in combined])
        assert costs == [0.5, 1.0]

    def test_get_combined_usage_with_both_period_boundaries(self, mongo_access, doc_tracker):
        """With both period_start and period_end, should return records in range [start, end)."""
        crud = UsageCRUD()

        user_email = "test_both_boundaries@example.com"

        # Create usage records across multiple months
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "dall-e", "cost": 2.0, "tokens_in": 100, "created_at": datetime(2026, 5, 20)},
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.5, "tokens_in": 80, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Query with March 1 to August 1 (exclusive)
        period_start = datetime(2026, 3, 1)
        period_end = datetime(2026, 8, 1)
        combined = crud._get_combined_usage([user_email], period_start, period_end)

        # Should return 2 records (March and May, but not January or August)
        assert len(combined) == 2
        costs = sorted([item["cost"] for item in combined])
        assert costs == [0.5, 2.0]

    def test_get_combined_usage_filters_across_all_collections(self, mongo_access, doc_tracker):
        """Date filtering should work across prompt_db, image_db, and video_db."""
        crud = UsageCRUD()

        user_email = "test_all_collections@example.com"

        # Insert records in all three collections with varied dates
        prompt_rec = {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 3, 15)}
        prompt_rec["_id"] = ObjectId()
        mongo_access.prompt_db.insert_one(prompt_rec)
        doc_tracker.track("prompt", prompt_rec["_id"])

        image_rec = {"user_email": user_email, "modelused": "dall-e", "cost": 2.0, "tokens_in": 100, "created_at": datetime(2026, 3, 20)}
        image_rec["_id"] = ObjectId()
        mongo_access.image_db.insert_one(image_rec)
        doc_tracker.track("image", image_rec["_id"])

        video_rec = {"user_email": user_email, "modelused": "video-gen", "cost": 5.0, "tokens_in": 200, "created_at": datetime(2026, 2, 10)}
        video_rec["_id"] = ObjectId()
        mongo_access.video_db.insert_one(video_rec)
        doc_tracker.track("video", video_rec["_id"])

        # Query for March only (period_start=Mar 1, period_end=Apr 1)
        period_start = datetime(2026, 3, 1)
        period_end = datetime(2026, 4, 1)
        combined = crud._get_combined_usage([user_email], period_start, period_end)

        # Should return 2 records (prompt and image from March, not video from February)
        assert len(combined) == 2
        types = sorted([item["type"] for item in combined])
        assert types == ["image", "text"]

    def test_get_combined_usage_boundary_exact_match(self, mongo_access, doc_tracker):
        """Records at exact period_start should be included, at period_end should be excluded."""
        crud = UsageCRUD()

        user_email = "test_boundaries@example.com"

        # Create records at exact boundaries
        boundary_start = datetime(2026, 3, 1, 0, 0, 0)
        boundary_end = datetime(2026, 4, 1, 0, 0, 0)

        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": boundary_start},  # Should be included
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": boundary_end},    # Should be excluded
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Query exactly March
        combined = crud._get_combined_usage([user_email], boundary_start, boundary_end)

        # Should return only 1 record (at start, not at end)
        assert len(combined) == 1
        assert combined[0]["cost"] == 1.0

    def test_get_combined_usage_empty_result_when_no_matching_records(self, mongo_access, doc_tracker):
        """Date filter with no matching records should return empty list."""
        crud = UsageCRUD()

        user_email = "test_empty@example.com"

        # Create a record
        rec = {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)}
        rec["_id"] = ObjectId()
        mongo_access.prompt_db.insert_one(rec)
        doc_tracker.track("prompt", rec["_id"])

        # Query for a different month with no records
        period_start = datetime(2026, 8, 1)
        period_end = datetime(2026, 9, 1)
        combined = crud._get_combined_usage([user_email], period_start, period_end)

        # Should return empty list
        assert len(combined) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
