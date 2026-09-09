"""
Integration tests for SessionTemplateService with org-scoping and access control.
Uses doc_tracker for automatic cleanup.
"""

import pytest
from datetime import datetime
from bson import ObjectId

from app.models.session_template_model import (
    SessionTemplateCreate,
    SessionTemplateUpdate,
    TemplateType,
)
from app.models.users_model import UserDisplay
from app.services.session_template_service import SessionTemplateService
from fastapi import HTTPException


@pytest.fixture
def service():
    """Initialize service for test"""
    return SessionTemplateService()


@pytest.fixture
def org_id():
    """Create organization ID for test"""
    return str(ObjectId())


@pytest.fixture
def other_org_id():
    """Create different organization ID"""
    return str(ObjectId())


@pytest.fixture
def superadmin_user(org_id):
    """Create SuperAdmin user"""
    return UserDisplay(
        id=str(ObjectId()),
        email="superadmin@test.com",
        prenom="Super",
        nom="Admin",
        matricule="SA-001",
        is_active=True,
        roles=["SuperAdmin"],
        organism_id=org_id,
    )


@pytest.fixture
def admin_user(org_id):
    """Create Admin user in org"""
    return UserDisplay(
        id=str(ObjectId()),
        email="admin@test.com",
        prenom="Admin",
        nom="User",
        matricule="ADM-001",
        is_active=True,
        roles=["Admin"],
        organism_id=org_id,
    )


@pytest.fixture
def other_admin_user(other_org_id):
    """Create Admin user in different org"""
    return UserDisplay(
        id=str(ObjectId()),
        email="other_admin@test.com",
        prenom="Other",
        nom="Admin",
        matricule="ADM-002",
        is_active=True,
        roles=["Admin"],
        organism_id=other_org_id,
    )


@pytest.fixture
def formateur_user(org_id):
    """Create Formateur user"""
    return UserDisplay(
        id=str(ObjectId()),
        email="formateur@test.com",
        prenom="Form",
        nom="Ateur",
        matricule="FMT-001",
        is_active=True,
        roles=["Formateur"],
        organism_id=org_id,
    )


@pytest.fixture
def sample_template(org_id):
    """Create sample template data"""
    return SessionTemplateCreate(
        name="Python 101 Video",
        description="Intro to Python",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4"],
        default_duration=120,
        organization_id=org_id,
    )


class TestSessionTemplateServiceCreate:
    """Test template creation with access control"""

    def test_create_template_as_superadmin(self, service, sample_template, superadmin_user, doc_tracker):
        """SuperAdmin can create template in any org"""
        result = service.create_template(sample_template, superadmin_user)

        assert result.id != ""
        assert result.name == sample_template.name
        assert result.organization_id == sample_template.organization_id

        doc_tracker.track("session_templates", result.id)

    def test_create_template_as_admin_forces_own_org(self, service, org_id, admin_user, doc_tracker):
        """Admin can create template but organization_id is forced to their org"""
        template_data = SessionTemplateCreate(
            name="Test Template",
            template_type=TemplateType.TEXT_COURSE,
            model_allocation=[],
            default_duration=60,
            organization_id=str(ObjectId()),  # Try to create in different org
        )

        result = service.create_template(template_data, admin_user)

        # Should be forced to admin's org
        assert result.organization_id == admin_user.organism_id
        doc_tracker.track("session_templates", result.id)

    def test_create_template_fails_for_formateur(self, service, sample_template, formateur_user):
        """Formateur cannot create templates"""
        with pytest.raises(HTTPException) as exc:
            service.create_template(sample_template, formateur_user)

        assert exc.value.status_code == 403

    def test_create_template_duplicate_name_in_org_fails(self, service, sample_template, superadmin_user, doc_tracker):
        """Cannot create template with duplicate name in same org"""
        # Create first template
        first = service.create_template(sample_template, superadmin_user)
        doc_tracker.track("session_templates", first.id)

        # Try to create duplicate
        duplicate = sample_template.model_copy()
        with pytest.raises(Exception) as exc:
            service.create_template(duplicate, superadmin_user)

        assert "already exists" in str(exc.value).lower() or "duplicate" in str(exc.value).lower()

    def test_create_template_same_name_different_org_succeeds(self, service, org_id, other_org_id, superadmin_user, doc_tracker):
        """Same template name can exist in different orgs"""
        template1 = SessionTemplateCreate(
            name="Shared Name",
            template_type=TemplateType.VIDEO_COURSE,
            model_allocation=[],
            default_duration=120,
            organization_id=org_id,
        )

        template2 = SessionTemplateCreate(
            name="Shared Name",
            template_type=TemplateType.VIDEO_COURSE,
            model_allocation=[],
            default_duration=120,
            organization_id=other_org_id,
        )

        result1 = service.create_template(template1, superadmin_user)
        result2 = service.create_template(template2, superadmin_user)

        assert result1.id != result2.id
        assert result1.organization_id == org_id
        assert result2.organization_id == other_org_id

        doc_tracker.track("session_templates", result1.id)
        doc_tracker.track("session_templates", result2.id)


@pytest.fixture
def global_template(superadmin_user):
    """Create global template data (organization_id=None)"""
    return SessionTemplateCreate(
        name="Global Python Template",
        description="Reusable Python course template",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4"],
        default_duration=120,
        organization_id=None,  # Global
    )


class TestSessionTemplateServiceRead:
    """Test template retrieval with org-scoping"""

    def test_get_all_templates_superadmin_can_see_all_orgs(
        self, service, sample_template, superadmin_user, other_org_id, doc_tracker
    ):
        """SuperAdmin can list templates from all orgs"""
        # Create template in org1
        t1 = service.create_template(sample_template, superadmin_user)
        doc_tracker.track("session_templates", t1.id)

        # Create template in org2
        t2_data = sample_template.model_copy(update={"name": "Other Org Template", "organization_id": other_org_id})
        t2 = service.create_template(t2_data, superadmin_user)
        doc_tracker.track("session_templates", t2.id)

        # SuperAdmin lists all
        all_templates = service.get_all_templates(superadmin_user, org_id=None)

        template_ids = [t.id for t in all_templates]
        assert t1.id in template_ids
        assert t2.id in template_ids

    def test_get_all_templates_admin_sees_only_own_org(
        self, service, sample_template, admin_user, superadmin_user, other_org_id, doc_tracker
    ):
        """Admin can only see templates from their own org"""
        # Create template in admin's org
        t1 = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", t1.id)

        # Create template in different org
        t2_data = sample_template.model_copy(update={"name": "Other Org", "organization_id": other_org_id})
        t2 = service.create_template(t2_data, superadmin_user)
        doc_tracker.track("session_templates", t2.id)

        # Admin lists templates
        admin_templates = service.get_all_templates(admin_user)

        template_ids = [t.id for t in admin_templates]
        assert t1.id in template_ids
        assert t2.id not in template_ids

    def test_get_template_by_id_respects_org_scoping(
        self, service, sample_template, admin_user, superadmin_user, other_org_id, doc_tracker
    ):
        """Cannot access template from different org"""
        # Create template in different org
        other_template_data = sample_template.model_copy(update={"organization_id": other_org_id})
        other_template = service.create_template(other_template_data, superadmin_user)
        doc_tracker.track("session_templates", other_template.id)

        # Admin tries to access it
        with pytest.raises(HTTPException) as exc:
            service.get_template(other_template.id, admin_user)

        assert exc.value.status_code == 404

    def test_get_global_template_visible_to_all_admins(self, service, global_template, admin_user, superadmin_user, doc_tracker):
        """Admin can READ global templates"""
        # SuperAdmin creates global template
        global_tmpl = service.create_template(global_template, superadmin_user)
        doc_tracker.track("session_templates", global_tmpl.id)

        # Admin can read it
        retrieved = service.get_template(global_tmpl.id, admin_user)
        assert retrieved.id == global_tmpl.id
        assert retrieved.organization_id is None

    def test_get_all_templates_admin_sees_global_plus_org_private(
        self, service, sample_template, global_template, admin_user, superadmin_user, doc_tracker
    ):
        """Admin sees global templates + their org's private templates"""
        # SuperAdmin creates global
        global_tmpl = service.create_template(global_template, superadmin_user)
        doc_tracker.track("session_templates", global_tmpl.id)

        # Admin creates private for their org
        private_tmpl = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", private_tmpl.id)

        # Admin lists: should see both
        templates = service.get_all_templates(admin_user)
        template_ids = [t.id for t in templates]

        assert global_tmpl.id in template_ids
        assert private_tmpl.id in template_ids


class TestSessionTemplateServiceUpdate:
    """Test template updates"""

    def test_update_template_description_succeeds(self, service, sample_template, admin_user, doc_tracker):
        """Can update description"""
        template = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", template.id)

        update_data = SessionTemplateUpdate(description="New description")
        updated = service.update_template(template.id, update_data, admin_user)

        assert updated.description == "New description"

    def test_update_template_duration_succeeds(self, service, sample_template, admin_user, doc_tracker):
        """Can update default_duration"""
        template = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", template.id)

        update_data = SessionTemplateUpdate(default_duration=240)
        updated = service.update_template(template.id, update_data, admin_user)

        assert updated.default_duration == 240

    def test_update_fails_for_non_admin(self, service, sample_template, formateur_user, admin_user, doc_tracker):
        """Only Admin/SuperAdmin can update"""
        template = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", template.id)

        update_data = SessionTemplateUpdate(description="Try update")

        with pytest.raises(HTTPException) as exc:
            service.update_template(template.id, update_data, formateur_user)

        assert exc.value.status_code == 403

    def test_cannot_update_immutable_fields(self, service, sample_template, admin_user, doc_tracker):
        """Immutable fields (name, template_type, organization_id) should not be updatable via update endpoint"""
        # Note: SessionTemplateUpdate doesn't include immutable fields, so trying to update them
        # would require directly manipulating MongoDB, which is not the service API
        # This test documents the intent
        template = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", template.id)

        # Update endpoint only accepts updateable fields
        update_data = SessionTemplateUpdate(description="New desc")
        updated = service.update_template(template.id, update_data, admin_user)

        # Immutable fields unchanged
        assert updated.name == sample_template.name
        assert updated.template_type == sample_template.template_type
        assert updated.organization_id == sample_template.organization_id

    def test_admin_cannot_update_global_template(self, service, global_template, admin_user, superadmin_user, doc_tracker):
        """Admin cannot UPDATE global templates (org_id=None)   SuperAdmin-only"""
        # SuperAdmin creates global template
        global_tmpl = service.create_template(global_template, superadmin_user)
        doc_tracker.track("session_templates", global_tmpl.id)

        # Admin tries to update it
        update_data = SessionTemplateUpdate(description="Admin trying to update")
        with pytest.raises(HTTPException) as exc:
            service.update_template(global_tmpl.id, update_data, admin_user)

        assert exc.value.status_code == 403
        assert "global" in exc.value.detail.lower()

    def test_superadmin_can_update_global_template(self, service, global_template, superadmin_user, doc_tracker):
        """SuperAdmin can UPDATE global templates"""
        # SuperAdmin creates global
        global_tmpl = service.create_template(global_template, superadmin_user)
        doc_tracker.track("session_templates", global_tmpl.id)

        # SuperAdmin updates it
        update_data = SessionTemplateUpdate(description="Updated by SuperAdmin")
        updated = service.update_template(global_tmpl.id, update_data, superadmin_user)

        assert updated.description == "Updated by SuperAdmin"


class TestSessionTemplateServiceDelete:
    """Test template deletion"""

    def test_delete_template_as_admin_succeeds(self, service, sample_template, admin_user, doc_tracker):
        """Admin can delete own org template"""
        template = service.create_template(sample_template, admin_user)
        template_id = template.id

        result = service.delete_template(template_id, admin_user)

        assert "deleted" in result["message"].lower()
        # Verify it's gone
        with pytest.raises(HTTPException) as exc:
            service.get_template(template_id, admin_user)
        assert exc.value.status_code == 404

    def test_delete_fails_for_formateur(self, service, sample_template, formateur_user, admin_user, doc_tracker):
        """Formateur cannot delete templates"""
        template = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", template.id)

        with pytest.raises(HTTPException) as exc:
            service.delete_template(template.id, formateur_user)

        assert exc.value.status_code == 403

    def test_delete_fails_for_other_admin(
        self, service, sample_template, admin_user, other_admin_user, doc_tracker
    ):
        """Admin cannot delete template from different org"""
        template = service.create_template(sample_template, admin_user)
        doc_tracker.track("session_templates", template.id)

        with pytest.raises(HTTPException) as exc:
            service.delete_template(template.id, other_admin_user)

        assert exc.value.status_code == 404

    def test_admin_cannot_delete_global_template(self, service, global_template, admin_user, superadmin_user, doc_tracker):
        """Admin cannot DELETE global templates (org_id=None)   SuperAdmin-only"""
        # SuperAdmin creates global template
        global_tmpl = service.create_template(global_template, superadmin_user)
        doc_tracker.track("session_templates", global_tmpl.id)

        # Admin tries to delete it
        with pytest.raises(HTTPException) as exc:
            service.delete_template(global_tmpl.id, admin_user)

        assert exc.value.status_code == 403
        assert "global" in exc.value.detail.lower()

    def test_superadmin_can_delete_global_template(self, service, global_template, superadmin_user, doc_tracker):
        """SuperAdmin can DELETE global templates"""
        # SuperAdmin creates global
        global_tmpl = service.create_template(global_template, superadmin_user)
        template_id = global_tmpl.id

        # SuperAdmin deletes it
        result = service.delete_template(template_id, superadmin_user)
        assert "deleted" in result["message"].lower()

        # Verify it's gone
        with pytest.raises(HTTPException) as exc:
            service.get_template(template_id, superadmin_user)
        assert exc.value.status_code == 404
