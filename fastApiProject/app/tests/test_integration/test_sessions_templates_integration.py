"""
Tests d'intégration de SessionTemplateService : création, lecture, modification et suppression des templates,
avec cloisonnement par organisme et contrôle d'accès.
"""

import pytest
from app.core.exceptions import ValidationException
from app.models.session_template_model import (
    SessionTemplateCreate,
    SessionTemplateUpdate,
    TemplateType,
)
from app.models.users_model import UserDisplay
from app.services.session_template_service import SessionTemplateService
from bson import ObjectId
from fastapi import HTTPException


@pytest.fixture
def service():
    return SessionTemplateService()


@pytest.fixture
def org_id():
    return str(ObjectId())


@pytest.fixture
def other_org_id():
    return str(ObjectId())


@pytest.fixture
def utilisateur_superadmin(org_id):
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
def utilisateur_admin(org_id):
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
def autre_utilisateur_admin(other_org_id):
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
def utilisateur_formateur(org_id):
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
def template_exemple(org_id):
    return SessionTemplateCreate(
        name="Python 101 Video",
        description="Intro to Python",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4"],
        default_duration=120,
        organization_id=org_id,
    )


class TestServiceDesTemplatesCreation:

    def test_superadmin_cree_un_template_dans_n_importe_quel_organisme(self, service, template_exemple, utilisateur_superadmin, suivi_documents):
        result = service.creer_template(template_exemple, utilisateur_superadmin)

        assert result.id != ""
        assert result.name == template_exemple.name
        assert result.organization_id == template_exemple.organization_id

        suivi_documents.suivre_document("session_templates", result.id)

    def test_admin_cree_un_template_force_dans_son_organisme(self, service, org_id, utilisateur_admin, suivi_documents):
        template_data = SessionTemplateCreate(
            name="Test Template",
            template_type=TemplateType.TEXT_COURSE,
            model_allocation=[],
            default_duration=60,
            organization_id=str(ObjectId()),  # Tente de créer dans un autre organisme
        )

        result = service.creer_template(template_data, utilisateur_admin)

        assert result.organization_id == utilisateur_admin.organism_id
        suivi_documents.suivre_document("session_templates", result.id)

    def test_formateur_ne_peut_pas_creer_de_template(self, service, template_exemple, utilisateur_formateur):
        with pytest.raises(HTTPException) as exc:
            service.creer_template(template_exemple, utilisateur_formateur)

        assert exc.value.status_code == 403

    def test_creation_refusee_si_nom_en_doublon_dans_l_organisme(self, service, template_exemple, utilisateur_superadmin, suivi_documents):
        first = service.creer_template(template_exemple, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", first.id)

        with pytest.raises(ValidationException) as exc:
            service.creer_template(template_exemple.model_copy(), utilisateur_superadmin)

        assert exc.value.status_code == 400
        assert exc.value.message == "Un template nommé 'Python 101 Video' existe déjà"

    def test_meme_nom_de_template_accepte_dans_un_autre_organisme(self, service, org_id, other_org_id, utilisateur_superadmin, suivi_documents):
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

        result1 = service.creer_template(template1, utilisateur_superadmin)
        result2 = service.creer_template(template2, utilisateur_superadmin)

        assert result1.id != result2.id
        assert result1.organization_id == org_id
        assert result2.organization_id == other_org_id

        suivi_documents.suivre_document("session_templates", result1.id)
        suivi_documents.suivre_document("session_templates", result2.id)


@pytest.fixture
def template_global(utilisateur_superadmin):
    return SessionTemplateCreate(
        name="Global Python Template",
        description="Reusable Python course template",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4"],
        default_duration=120,
        organization_id=None,  # Global
    )


class TestServiceDesTemplatesLecture:

    def test_superadmin_liste_les_templates_de_tous_les_organismes(
        self, service, template_exemple, utilisateur_superadmin, other_org_id, suivi_documents
    ):
        t1 = service.creer_template(template_exemple, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", t1.id)

        t2_data = template_exemple.model_copy(update={"name": "Other Org Template", "organization_id": other_org_id})
        t2 = service.creer_template(t2_data, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", t2.id)

        all_templates = service.obtenir_tous_les_templates(utilisateur_superadmin, org_id=None)

        template_ids = []
        for t in all_templates:
            template_ids.append(t.id)
        assert t1.id in template_ids
        assert t2.id in template_ids

    def test_admin_liste_les_templates_de_son_organisme_et_les_globaux_seulement(
        self, service, template_exemple, template_global, utilisateur_admin, utilisateur_superadmin, other_org_id,
        suivi_documents,
    ):
        prive = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", prive.id)
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)
        autre_data = template_exemple.model_copy(update={"name": "Other Org", "organization_id": other_org_id})
        autre = service.creer_template(autre_data, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", autre.id)

        template_ids = []
        for t in service.obtenir_tous_les_templates(utilisateur_admin):
            template_ids.append(t.id)

        assert prive.id in template_ids
        assert global_tmpl.id in template_ids
        assert autre.id not in template_ids

    def test_lecture_par_id_refusee_pour_un_autre_organisme(
        self, service, template_exemple, utilisateur_admin, utilisateur_superadmin, other_org_id, suivi_documents
    ):
        other_template_data = template_exemple.model_copy(update={"organization_id": other_org_id})
        other_template = service.creer_template(other_template_data, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", other_template.id)

        with pytest.raises(HTTPException) as exc:
            service.obtenir_template(other_template.id, utilisateur_admin)

        assert exc.value.status_code == 404

    def test_admin_peut_lire_un_template_global(self, service, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents):
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        retrieved = service.obtenir_template(global_tmpl.id, utilisateur_admin)
        assert retrieved.id == global_tmpl.id
        assert retrieved.organization_id is None


class TestServiceDesTemplatesModification:

    def test_modification_des_champs_modifiables_sans_toucher_aux_immuables(
        self, service, template_exemple, utilisateur_admin, suivi_documents
    ):
        """Description et durée changent ; nom, type et organisme ne font pas partie de SessionTemplateUpdate."""
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        updated = service.mettre_a_jour_template(
            template.id, SessionTemplateUpdate(description="New description", default_duration=240), utilisateur_admin
        )

        assert updated.description == "New description"
        assert updated.default_duration == 240
        assert updated.name == template_exemple.name
        assert updated.template_type == template_exemple.template_type
        assert updated.organization_id == template_exemple.organization_id

    def test_modification_refusee_aux_non_admins(self, service, template_exemple, utilisateur_formateur, utilisateur_admin, suivi_documents):
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        update_data = SessionTemplateUpdate(description="Try update")

        with pytest.raises(HTTPException) as exc:
            service.mettre_a_jour_template(template.id, update_data, utilisateur_formateur)

        assert exc.value.status_code == 403

    def test_admin_ne_peut_pas_modifier_un_template_global(self, service, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents):
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        update_data = SessionTemplateUpdate(description="Admin trying to update")
        with pytest.raises(HTTPException) as exc:
            service.mettre_a_jour_template(global_tmpl.id, update_data, utilisateur_admin)

        assert exc.value.status_code == 403
        assert "globaux" in exc.value.detail.lower()

    def test_superadmin_peut_modifier_un_template_global(self, service, template_global, utilisateur_superadmin, suivi_documents):
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        update_data = SessionTemplateUpdate(description="Updated by SuperAdmin")
        updated = service.mettre_a_jour_template(global_tmpl.id, update_data, utilisateur_superadmin)

        assert updated.description == "Updated by SuperAdmin"


class TestServiceDesTemplatesSuppression:

    def test_admin_supprime_un_template_de_son_organisme(self, service, template_exemple, utilisateur_admin, suivi_documents):
        template = service.creer_template(template_exemple, utilisateur_admin)
        template_id = template.id

        result = service.supprimer_template(template_id, utilisateur_admin)

        assert "supprimé" in result["message"].lower()
        with pytest.raises(HTTPException) as exc:
            service.obtenir_template(template_id, utilisateur_admin)
        assert exc.value.status_code == 404

    def test_formateur_ne_peut_pas_supprimer_de_template(self, service, template_exemple, utilisateur_formateur, utilisateur_admin, suivi_documents):
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        with pytest.raises(HTTPException) as exc:
            service.supprimer_template(template.id, utilisateur_formateur)

        assert exc.value.status_code == 403

    def test_admin_ne_peut_pas_supprimer_un_template_d_un_autre_organisme(
        self, service, template_exemple, utilisateur_admin, autre_utilisateur_admin, suivi_documents
    ):
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        with pytest.raises(HTTPException) as exc:
            service.supprimer_template(template.id, autre_utilisateur_admin)

        assert exc.value.status_code == 404

    def test_admin_ne_peut_pas_supprimer_un_template_global(self, service, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents):
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        with pytest.raises(HTTPException) as exc:
            service.supprimer_template(global_tmpl.id, utilisateur_admin)

        assert exc.value.status_code == 403
        assert "globaux" in exc.value.detail.lower()

    def test_superadmin_peut_supprimer_un_template_global(self, service, template_global, utilisateur_superadmin, suivi_documents):
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        template_id = global_tmpl.id

        result = service.supprimer_template(template_id, utilisateur_superadmin)
        assert "supprimé" in result["message"].lower()

        with pytest.raises(HTTPException) as exc:
            service.obtenir_template(template_id, utilisateur_superadmin)
        assert exc.value.status_code == 404
