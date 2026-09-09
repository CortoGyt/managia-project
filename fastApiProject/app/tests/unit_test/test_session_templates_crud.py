"""
Unit tests for SessionTemplate CRUD operations.
Tests pure CRUD layer without service logic or access control.
"""

import pytest
from datetime import datetime, timezone
from bson import ObjectId

from app.models.session_template_model import (
    SessionTemplateBase,
    SessionTemplateCreate,
    SessionTemplateUpdate,
    TemplateType,
)
from app.crud.session_templates_crud import SessionTemplateCRUD


class TestSessionTemplateCRUD:
    """Test SessionTemplateCRUD operations"""

    @pytest.fixture
    def crud(self):
        """Initialize CRUD for test"""
        return SessionTemplateCRUD()

    @pytest.fixture
    def sample_template(self):
        """Create sample template data"""
        return SessionTemplateCreate(
            name="Python 101 Video Template",
            description="Intro to Python with video content",
            template_type=TemplateType.VIDEO_COURSE,
            model_allocation=["gpt-4", "claude-3"],
            default_duration=120,
            organization_id=str(ObjectId()),
        )

    def test_create_template_success(self, crud, sample_template, doc_tracker):
        """Test creating template stores all fields correctly"""
        result = crud.create_template(sample_template)

        assert result is not None
        assert "_id" in result
        assert result["name"] == sample_template.name
        assert result["description"] == sample_template.description
        assert result["template_type"] == sample_template.template_type
        assert result["model_allocation"] == sample_template.model_allocation
        assert result["default_duration"] == sample_template.default_duration
        assert result["organization_id"] == sample_template.organization_id
        assert "created_at" in result
        assert "updated_at" in result

        # Track for cleanup
        doc_tracker.track("session_templates", result["_id"])

    def test_get_template_success(self, crud, sample_template, doc_tracker):
        """Test retrieving template by ID"""
        created = crud.create_template(sample_template)
        doc_tracker.track("session_templates", created["_id"])

        retrieved = crud.get_template(str(created["_id"]))

        assert retrieved is not None
        assert retrieved["_id"] == created["_id"]
        assert retrieved["name"] == sample_template.name

    def test_get_template_not_found(self, crud):
        """Test get returns None for non-existent ID"""
        fake_id = str(ObjectId())
        result = crud.get_template(fake_id)
        assert result is None

    def test_get_all_templates_by_org(self, crud, sample_template, doc_tracker):
        """Test listing templates filtered by org"""
        org_id = sample_template.organization_id

        # Create multiple templates
        t1 = sample_template.model_copy(update={"name": "Template 1"})
        t2 = sample_template.model_copy(update={"name": "Template 2"})
        created1 = crud.create_template(t1)
        created2 = crud.create_template(t2)
        doc_tracker.track("session_templates", created1["_id"])
        doc_tracker.track("session_templates", created2["_id"])

        # Create template in different org (should not be returned)
        other_org = sample_template.model_copy(
            update={
                "name": "Other Org Template",
                "organization_id": str(ObjectId()),
            }
        )
        created_other = crud.create_template(other_org)
        doc_tracker.track("session_templates", created_other["_id"])

        # Query by org
        results = crud.get_all_templates({"organization_id": org_id})

        assert len(results) == 2
        assert all(t["organization_id"] == org_id for t in results)
        assert {t["name"] for t in results} == {"Template 1", "Template 2"}

    def test_get_all_templates_sorted(self, crud, sample_template, doc_tracker):
        """Test templates sorted by created_at descending (newest first)"""
        import time

        org_id = sample_template.organization_id
        t1 = sample_template.model_copy(update={"name": "First"})
        created1 = crud.create_template(t1)
        doc_tracker.track("session_templates", created1["_id"])

        time.sleep(0.1)  # Ensure different timestamps

        t2 = sample_template.model_copy(update={"name": "Second"})
        created2 = crud.create_template(t2)
        doc_tracker.track("session_templates", created2["_id"])

        results = crud.get_all_templates({"organization_id": org_id})

        # Should be sorted newest first
        assert results[0]["name"] == "Second"
        assert results[1]["name"] == "First"

    def test_update_template_success(self, crud, sample_template, doc_tracker):
        """Test updating template fields"""
        created = crud.create_template(sample_template)
        doc_tracker.track("session_templates", created["_id"])

        update_data = SessionTemplateUpdate(
            description="Updated description",
            default_duration=180,
            model_allocation=["gpt-4-turbo"],
        )

        updated = crud.update_template(str(created["_id"]), update_data)

        assert updated is not None
        assert updated["description"] == "Updated description"
        assert updated["default_duration"] == 180
        assert updated["model_allocation"] == ["gpt-4-turbo"]
        # Immutable fields unchanged
        assert updated["name"] == sample_template.name
        assert updated["template_type"] == sample_template.template_type

    def test_update_template_partial(self, crud, sample_template, doc_tracker):
        """Test partial update (only some fields)"""
        created = crud.create_template(sample_template)
        doc_tracker.track("session_templates", created["_id"])

        # Update only description
        update_data = SessionTemplateUpdate(description="Just description")
        updated = crud.update_template(str(created["_id"]), update_data)

        assert updated["description"] == "Just description"
        assert updated["default_duration"] == sample_template.default_duration  # Unchanged

    def test_update_template_not_found(self, crud):
        """Test update on non-existent template returns None"""
        fake_id = str(ObjectId())
        update_data = SessionTemplateUpdate(description="New desc")
        result = crud.update_template(fake_id, update_data)
        assert result is None

    def test_delete_template_success(self, crud, sample_template, doc_tracker):
        """Test deleting template"""
        created = crud.create_template(sample_template)
        template_id = str(created["_id"])

        success = crud.delete_template(template_id)

        assert success is True
        # Verify it's gone
        retrieved = crud.get_template(template_id)
        assert retrieved is None

        # No need to track since we deleted it

    def test_delete_template_not_found(self, crud):
        """Test delete returns False for non-existent template"""
        fake_id = str(ObjectId())
        result = crud.delete_template(fake_id)
        assert result is False

    def test_template_timestamps_updated_on_update(self, crud, sample_template, doc_tracker):
        """Test that updated_at changes on update"""
        import time

        created = crud.create_template(sample_template)
        doc_tracker.track("session_templates", created["_id"])

        original_updated_at = created["updated_at"]
        # Defensive tz-aware normalization
        if original_updated_at.tzinfo is None:
            original_updated_at = original_updated_at.replace(tzinfo=timezone.utc)

        time.sleep(0.1)  # Ensure timestamp difference

        update_data = SessionTemplateUpdate(description="New desc")
        updated = crud.update_template(str(created["_id"]), update_data)

        # Defensive tz-aware normalization
        updated_at = updated["updated_at"]
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        assert updated_at > original_updated_at
