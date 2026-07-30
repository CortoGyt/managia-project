"""
Integration tests for SessionTemplate clone-to-session functionality.
Tests cloning templates into real Session instances with org-scoping and validation.
"""

import pytest
from datetime import datetime, timedelta
from bson import ObjectId

from app.models.session_template_model import (
    SessionTemplateCreate,
    TemplateType,
    CloneSessionTemplateRequest,
)
from app.models.session_model import SessionDisplay
from app.models.users_model import UserDisplay
from app.models.group_model import GroupCreate
from app.services.session_template_service import SessionTemplateService
from app.services.group_service import GroupService
from app.connector.connectorBDD import MongoAccess
from fastapi import HTTPException


@pytest.fixture
def template_service():
    """Initialize service for test"""
    return SessionTemplateService()


@pytest.fixture
def group_service():
    """Initialize group service for test"""
    return GroupService()


@pytest.fixture
def org_id(doc_tracker):
    """Create organization ID for test"""
    mongo = MongoAccess()
    org_data = {
        "name": f"Test Org {ObjectId()}",
        "slug": f"test-org-{ObjectId()}",
        "type": "university",
        "org_code": "TESTORG1",
        "created_at": datetime.utcnow(),
    }
    result = mongo.organismes_db.insert_one(org_data)
    doc_tracker.track("organismes", result.inserted_id)
    return str(result.inserted_id)


@pytest.fixture
def other_org_id(doc_tracker):
    """Create different organization ID"""
    mongo = MongoAccess()
    org_data = {
        "name": f"Other Org {ObjectId()}",
        "slug": f"other-org-{ObjectId()}",
        "type": "university",
        "org_code": "TESTORG2",
        "created_at": datetime.utcnow(),
    }
    result = mongo.organismes_db.insert_one(org_data)
    doc_tracker.track("organismes", result.inserted_id)
    return str(result.inserted_id)


@pytest.fixture
def superadmin_user(org_id, doc_tracker):
    """Create SuperAdmin user in database"""
    mongo = MongoAccess()
    user_data = {
        "email": f"superadmin_{ObjectId()}@test.com",
        "prenom": "Super",
        "nom": "Admin",
        "is_active": True,
        "roles": ["SuperAdmin"],
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.utcnow(),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.track("users", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def admin_user(org_id, doc_tracker):
    """Create Admin user in org"""
    mongo = MongoAccess()
    user_data = {
        "email": f"admin_{ObjectId()}@test.com",
        "prenom": "Admin",
        "nom": "User",
        "is_active": True,
        "roles": ["Admin"],
        "organism_id": org_id,
        "matricule": "TEST-XX-002",
        "created_at": datetime.utcnow(),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.track("users", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def formateur_user(org_id, doc_tracker):
    """Create Formateur user"""
    mongo = MongoAccess()
    user_data = {
        "email": f"formateur_{ObjectId()}@test.com",
        "prenom": "Formateur",
        "nom": "Test",
        "is_active": True,
        "roles": ["Formateur"],
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.utcnow(),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.track("users", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def formateur_other_org(other_org_id, doc_tracker):
    """Create Formateur in different org"""
    mongo = MongoAccess()
    user_data = {
        "email": f"formateur_other_{ObjectId()}@test.com",
        "prenom": "Formateur",
        "nom": "Other",
        "is_active": True,
        "roles": ["Formateur"],
        "organism_id": other_org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.utcnow(),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.track("users", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def forme_user(org_id, doc_tracker):
    """Create Formé (student) user - should NOT have clone/session creation access"""
    mongo = MongoAccess()
    user_data = {
        "email": f"forme_{ObjectId()}@test.com",
        "prenom": "Formé",
        "nom": "Student",
        "is_active": True,
        "roles": ["Formé"],
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.utcnow(),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.track("users", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def template_with_duration(template_service, org_id, superadmin_user, doc_tracker):
    """Create a template with default_duration=60 minutes"""
    template_data = SessionTemplateCreate(
        name="60-minute Video Template",
        description="Video content for 1 hour",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4", "claude-3"],
        default_duration=60,
        organization_id=org_id,
    )
    template = template_service.create_template(template_data, superadmin_user)
    doc_tracker.track("session_templates", template.id)
    return template


@pytest.fixture
def global_template(template_service, superadmin_user, doc_tracker):
    """Create a global (organization_id=None) template"""
    template_data = SessionTemplateCreate(
        name="Global 30-minute Template",
        description="Global template for all orgs",
        template_type=TemplateType.TEXT_COURSE,
        model_allocation=["gpt-3.5"],
        default_duration=30,
        organization_id=None,
    )
    template = template_service.create_template(template_data, superadmin_user)
    doc_tracker.track("session_templates", template.id)
    return template


@pytest.fixture
def group_with_formateur(group_service, org_id, formateur_user, doc_tracker):
    """Create a group with formateur as member"""
    group_data = GroupCreate(
        name="Test Group for Clone",
        description="Group for clone tests",
        organism_id=org_id,
    )
    group = group_service.create_group(group_data)
    doc_tracker.track("group", group.id)
    return group


class TestSessionTemplateClone:
    """Test cloning SessionTemplates into Sessions"""

    def test_clone_template_into_session_success(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test successful clone: creates session with template fields + request fields"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.clone_template_into_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Verify result is a real Session
        assert result is not None
        assert isinstance(result, SessionDisplay)
        assert result.id is not None

        # Verify template fields copied to session
        assert result.model_allocation == template_with_duration.model_allocation
        assert result.source_template_id == str(template_with_duration.id)

        # Verify request fields in session
        assert result.group_id == str(group_with_formateur.id)
        assert result.formateur_id == str(formateur_user.id)
        assert result.start_time == start_time

        # Verify end_time derived from default_duration (60 min)
        expected_end_time = start_time + timedelta(minutes=60)
        assert result.end_time == expected_end_time

        # Verify session name defaulted to template name
        assert result.session_name == template_with_duration.name

        # Track for cleanup
        doc_tracker.track("sessions", result.id)

    def test_clone_with_explicit_end_time(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test clone with explicit end_time overrides default_duration"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        explicit_end_time = start_time + timedelta(minutes=120)  # 2 hours, not 60

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            end_time=explicit_end_time,
        )

        result = template_service.clone_template_into_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Verify explicit end_time is used, not derived
        assert result.end_time == explicit_end_time
        assert result.end_time != (start_time + timedelta(minutes=60))

        doc_tracker.track("sessions", result.id)

    def test_clone_with_custom_session_name(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test clone with custom session_name overrides template name"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        custom_name = "Custom Session Name"

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            session_name=custom_name,
        )

        result = template_service.clone_template_into_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Verify custom name is used
        assert result.session_name == custom_name
        assert result.session_name != template_with_duration.name

        doc_tracker.track("sessions", result.id)

    def test_clone_with_custom_description(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test clone with custom description overrides template description"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        custom_desc = "Custom description for this session"

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            description=custom_desc,
        )

        result = template_service.clone_template_into_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Verify custom description is used
        assert result.description == custom_desc
        assert result.description != template_with_duration.description

        doc_tracker.track("sessions", result.id)

    def test_clone_template_not_found(
        self, template_service, formateur_user, group_with_formateur
    ):
        """Test clone fails if template not found"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        fake_template_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.clone_template_into_session(
                fake_template_id, clone_request, formateur_user
            )

        assert exc_info.value.status_code == 404

    def test_clone_template_visibility_denied(
        self, template_service, template_with_duration, org_id, formateur_other_org, group_with_formateur
    ):
        """Test clone fails if template not visible (different org, not global)"""
        start_time = datetime.utcnow() + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_other_org.id),
            start_time=start_time,
        )

        # formateur_other_org is in different org, template is in original org (not global)
        with pytest.raises(HTTPException) as exc_info:
            template_service.clone_template_into_session(
                str(template_with_duration.id), clone_request, formateur_other_org
            )

        assert exc_info.value.status_code == 404

    def test_clone_global_template_visible_to_all_orgs(
        self, template_service, global_template, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test clone succeeds when cloning global template from any org"""
        start_time = datetime.utcnow() + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.clone_template_into_session(
            str(global_template.id), clone_request, formateur_user
        )

        # Verify global template cloned successfully
        assert result.source_template_id == str(global_template.id)
        assert result.model_allocation == global_template.model_allocation

        doc_tracker.track("sessions", result.id)

    def test_clone_invalid_group_id_fails(
        self, template_service, template_with_duration, formateur_user, doc_tracker
    ):
        """Test clone fails if group_id doesn't exist (delegated to create_session)"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        fake_group_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=fake_group_id,
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.clone_template_into_session(
                str(template_with_duration.id), clone_request, formateur_user
            )

        # Should raise 404 from create_session (group not found)
        assert exc_info.value.status_code == 404

    def test_clone_invalid_formateur_id_fails(
        self, template_service, template_with_duration, group_with_formateur, admin_user, doc_tracker
    ):
        """Test clone fails if formateur_id doesn't exist (delegated to create_session)"""
        from pydantic import ValidationError
        start_time = datetime.utcnow() + timedelta(hours=1)
        fake_formateur_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=fake_formateur_id,
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.clone_template_into_session(
                str(template_with_duration.id), clone_request, admin_user
            )

        # Should raise 404 from create_session (user not found)
        assert exc_info.value.status_code == 404

    def test_clone_end_time_validation_fails(
        self, template_service, template_with_duration, formateur_user, group_with_formateur
    ):
        """Test clone fails if end_time <= start_time (caught at Pydantic validation level)"""
        from pydantic_core import ValidationError
        start_time = datetime.utcnow() + timedelta(hours=1)
        invalid_end_time = start_time - timedelta(minutes=10)  # Before start

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            end_time=invalid_end_time,
        )

        with pytest.raises(ValidationError):
            template_service.clone_template_into_session(
                str(template_with_duration.id), clone_request, formateur_user
            )

    def test_clone_source_template_id_immutable(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test source_template_id is set at creation and cannot be None"""
        start_time = datetime.utcnow() + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.clone_template_into_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Verify source_template_id is set and correct
        assert result.source_template_id is not None
        assert result.source_template_id == str(template_with_duration.id)

        doc_tracker.track("sessions", result.id)

    def test_clone_respects_model_allocation_from_template(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test cloned session has template's model_allocation"""
        start_time = datetime.utcnow() + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.clone_template_into_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Verify model_allocation matches template
        assert result.model_allocation == template_with_duration.model_allocation
        assert "gpt-4" in result.model_allocation
        assert "claude-3" in result.model_allocation

        doc_tracker.track("sessions", result.id)

    def test_clone_forme_unauthorized(self, template_service, template_with_duration, forme_user, group_with_formateur):
        """Test that Formé (student) role CANNOT clone templates - should get 403 Forbidden"""
        start_time = datetime.utcnow() + timedelta(hours=1)
        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(group_with_formateur.id),  # dummy, won't reach service
            start_time=start_time,
        )

        # Attempt clone as Formé user, should fail at permission check
        with pytest.raises(HTTPException) as exc_info:
            template_service.clone_template_into_session(
                str(template_with_duration.id), clone_request, forme_user
            )
        # Verify it's a 403 access denied, not a 404 or 400
        assert exc_info.value.status_code == 403
        assert "unauthorized" in exc_info.value.detail.lower() or "denied" in exc_info.value.detail.lower()
