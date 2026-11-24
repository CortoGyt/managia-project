"""
Tests d'intégration pour SessionTemplateService, avec cloisonnement par
organisme et contrôle d'accès.
Utilise suivi_documents pour le nettoyage automatique.
"""


import pytest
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
    """Initialise le service pour le test"""
    return SessionTemplateService()


@pytest.fixture
def org_id():
    """Crée un ID d'organisme pour le test"""
    return str(ObjectId())


@pytest.fixture
def other_org_id():
    """Crée un ID d'organisme différent"""
    return str(ObjectId())


@pytest.fixture
def utilisateur_superadmin(org_id):
    """Crée un utilisateur SuperAdmin"""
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
    """Crée un utilisateur Admin dans l'organisme"""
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
    """Crée un utilisateur Admin dans un organisme différent"""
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
    """Crée un utilisateur Formateur"""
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
    """Crée des données de modèle d'exemple"""
    return SessionTemplateCreate(
        name="Python 101 Video",
        description="Intro to Python",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4"],
        default_duration=120,
        organization_id=org_id,
    )


class TestServiceDesTemplatesCreation:
    """Teste la création de modèles avec contrôle d'accès"""

    def test_superadmin_cree_un_template_dans_n_importe_quel_organisme(self, service, template_exemple, utilisateur_superadmin, suivi_documents):
        """Le SuperAdmin peut créer un modèle dans n'importe quel organisme"""
        result = service.creer_template(template_exemple, utilisateur_superadmin)

        assert result.id != ""
        assert result.name == template_exemple.name
        assert result.organization_id == template_exemple.organization_id

        suivi_documents.suivre_document("session_templates", result.id)

    def test_admin_cree_un_template_force_dans_son_organisme(self, service, org_id, utilisateur_admin, suivi_documents):
        """L'Admin peut créer un modèle mais organization_id est contraint à son organisme"""
        template_data = SessionTemplateCreate(
            name="Test Template",
            template_type=TemplateType.TEXT_COURSE,
            model_allocation=[],
            default_duration=60,
            organization_id=str(ObjectId()),  # Tente de créer dans un autre organisme
        )

        result = service.creer_template(template_data, utilisateur_admin)

        # Doit être contraint à l'organisme de l'admin
        assert result.organization_id == utilisateur_admin.organism_id
        suivi_documents.suivre_document("session_templates", result.id)

    def test_formateur_ne_peut_pas_creer_de_template(self, service, template_exemple, utilisateur_formateur):
        """Le Formateur ne peut pas créer de modèles"""
        with pytest.raises(HTTPException) as exc:
            service.creer_template(template_exemple, utilisateur_formateur)

        assert exc.value.status_code == 403

    def test_creation_refusee_si_nom_en_doublon_dans_l_organisme(self, service, template_exemple, utilisateur_superadmin, suivi_documents):
        """Impossible de créer un modèle avec un nom en doublon dans le même organisme"""
        # Création du premier modèle
        first = service.creer_template(template_exemple, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", first.id)

        # Tentative de création d'un doublon
        duplicate = template_exemple.model_copy()
        with pytest.raises(Exception) as exc:
            service.creer_template(duplicate, utilisateur_superadmin)

        assert "existe déjà" in str(exc.value).lower() or "duplicate" in str(exc.value).lower()

    def test_meme_nom_de_template_accepte_dans_un_autre_organisme(self, service, org_id, other_org_id, utilisateur_superadmin, suivi_documents):
        """Le même nom de modèle peut exister dans des organismes différents"""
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
    """Crée des données de modèle global (organization_id=None)"""
    return SessionTemplateCreate(
        name="Global Python Template",
        description="Reusable Python course template",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["gpt-4"],
        default_duration=120,
        organization_id=None,  # Global
    )


class TestServiceDesTemplatesLecture:
    """Teste la récupération des modèles avec cloisonnement par organisme"""

    def test_superadmin_liste_les_templates_de_tous_les_organismes(
        self, service, template_exemple, utilisateur_superadmin, other_org_id, suivi_documents
    ):
        """Le SuperAdmin peut lister les modèles de tous les organismes"""
        # Création du modèle dans org1
        t1 = service.creer_template(template_exemple, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", t1.id)

        # Création du modèle dans org2
        t2_data = template_exemple.model_copy(update={"name": "Other Org Template", "organization_id": other_org_id})
        t2 = service.creer_template(t2_data, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", t2.id)

        # Le SuperAdmin liste tout
        all_templates = service.obtenir_tous_les_templates(utilisateur_superadmin, org_id=None)

        template_ids = []
        for t in all_templates:
            template_ids.append(t.id)
        assert t1.id in template_ids
        assert t2.id in template_ids

    def test_admin_ne_liste_que_les_templates_de_son_organisme(
        self, service, template_exemple, utilisateur_admin, utilisateur_superadmin, other_org_id, suivi_documents
    ):
        """L'Admin ne peut voir que les modèles de son propre organisme"""
        # Création du modèle dans l'organisme de l'admin
        t1 = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", t1.id)

        # Création du modèle dans un organisme différent
        t2_data = template_exemple.model_copy(update={"name": "Other Org", "organization_id": other_org_id})
        t2 = service.creer_template(t2_data, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", t2.id)

        # L'Admin liste les modèles
        admin_templates = service.obtenir_tous_les_templates(utilisateur_admin)

        template_ids = []
        for t in admin_templates:
            template_ids.append(t.id)
        assert t1.id in template_ids
        assert t2.id not in template_ids

    def test_lecture_par_id_refusee_pour_un_autre_organisme(
        self, service, template_exemple, utilisateur_admin, utilisateur_superadmin, other_org_id, suivi_documents
    ):
        """Impossible d'accéder à un modèle d'un organisme différent"""
        # Création du modèle dans un organisme différent
        other_template_data = template_exemple.model_copy(update={"organization_id": other_org_id})
        other_template = service.creer_template(other_template_data, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", other_template.id)

        # L'Admin tente d'y accéder
        with pytest.raises(HTTPException) as exc:
            service.obtenir_template(other_template.id, utilisateur_admin)

        assert exc.value.status_code == 404

    def test_admin_peut_lire_un_template_global(self, service, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents):
        """L'Admin peut LIRE les modèles globaux"""
        # Le SuperAdmin crée un modèle global
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        # L'Admin peut le lire
        retrieved = service.obtenir_template(global_tmpl.id, utilisateur_admin)
        assert retrieved.id == global_tmpl.id
        assert retrieved.organization_id is None

    def test_admin_voit_les_templates_globaux_et_ceux_de_son_organisme(
        self, service, template_exemple, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents
    ):
        """L'Admin voit les modèles globaux + les modèles privés de son organisme"""
        # Le SuperAdmin crée un modèle global
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        # L'Admin crée un modèle privé pour son organisme
        private_tmpl = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", private_tmpl.id)

        # La liste de l'Admin devrait contenir les deux
        templates = service.obtenir_tous_les_templates(utilisateur_admin)
        template_ids = []
        for t in templates:
            template_ids.append(t.id)

        assert global_tmpl.id in template_ids
        assert private_tmpl.id in template_ids


class TestServiceDesTemplatesModification:
    """Teste les mises à jour de modèles"""

    def test_modification_de_la_description_reussit(self, service, template_exemple, utilisateur_admin, suivi_documents):
        """Peut mettre à jour la description"""
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        update_data = SessionTemplateUpdate(description="New description")
        updated = service.mettre_a_jour_template(template.id, update_data, utilisateur_admin)

        assert updated.description == "New description"

    def test_modification_de_la_duree_par_defaut_reussit(self, service, template_exemple, utilisateur_admin, suivi_documents):
        """Peut mettre à jour default_duration"""
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        update_data = SessionTemplateUpdate(default_duration=240)
        updated = service.mettre_a_jour_template(template.id, update_data, utilisateur_admin)

        assert updated.default_duration == 240

    def test_modification_refusee_aux_non_admins(self, service, template_exemple, utilisateur_formateur, utilisateur_admin, suivi_documents):
        """Seuls l'Admin/SuperAdmin peuvent mettre à jour"""
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        update_data = SessionTemplateUpdate(description="Try update")

        with pytest.raises(HTTPException) as exc:
            service.mettre_a_jour_template(template.id, update_data, utilisateur_formateur)

        assert exc.value.status_code == 403

    def test_champs_immuables_inchanges_apres_modification(self, service, template_exemple, utilisateur_admin, suivi_documents):
        """Les champs immuables (name, template_type, organization_id) ne devraient pas être modifiables via l'endpoint de mise à jour"""
        # Note : SessionTemplateUpdate n'inclut pas les champs immuables, donc tenter de les
        # modifier nécessiterait de manipuler directement MongoDB, ce qui n'est pas l'API du service.
        # Ce test documente l'intention.
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        # L'endpoint de mise à jour n'accepte que les champs modifiables
        update_data = SessionTemplateUpdate(description="New desc")
        updated = service.mettre_a_jour_template(template.id, update_data, utilisateur_admin)

        # Les champs immuables restent inchangés
        assert updated.name == template_exemple.name
        assert updated.template_type == template_exemple.template_type
        assert updated.organization_id == template_exemple.organization_id

    def test_admin_ne_peut_pas_modifier_un_template_global(self, service, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents):
        """L'Admin ne peut pas METTRE À JOUR les modèles globaux (org_id=None) : réservé au SuperAdmin"""
        # Le SuperAdmin crée un modèle global
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        # L'Admin tente de le mettre à jour
        update_data = SessionTemplateUpdate(description="Admin trying to update")
        with pytest.raises(HTTPException) as exc:
            service.mettre_a_jour_template(global_tmpl.id, update_data, utilisateur_admin)

        assert exc.value.status_code == 403
        assert "globaux" in exc.value.detail.lower()

    def test_superadmin_peut_modifier_un_template_global(self, service, template_global, utilisateur_superadmin, suivi_documents):
        """Le SuperAdmin peut METTRE À JOUR les modèles globaux"""
        # Le SuperAdmin crée un modèle global
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        # Le SuperAdmin le met à jour
        update_data = SessionTemplateUpdate(description="Updated by SuperAdmin")
        updated = service.mettre_a_jour_template(global_tmpl.id, update_data, utilisateur_superadmin)

        assert updated.description == "Updated by SuperAdmin"


class TestServiceDesTemplatesSuppression:
    """Teste la suppression de modèles"""

    def test_admin_supprime_un_template_de_son_organisme(self, service, template_exemple, utilisateur_admin, suivi_documents):
        """L'Admin peut supprimer un modèle de son propre organisme"""
        template = service.creer_template(template_exemple, utilisateur_admin)
        template_id = template.id

        result = service.supprimer_template(template_id, utilisateur_admin)

        assert "supprimé" in result["message"].lower()
        # Vérifie qu'il a bien disparu
        with pytest.raises(HTTPException) as exc:
            service.obtenir_template(template_id, utilisateur_admin)
        assert exc.value.status_code == 404

    def test_formateur_ne_peut_pas_supprimer_de_template(self, service, template_exemple, utilisateur_formateur, utilisateur_admin, suivi_documents):
        """Le Formateur ne peut pas supprimer de modèles"""
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        with pytest.raises(HTTPException) as exc:
            service.supprimer_template(template.id, utilisateur_formateur)

        assert exc.value.status_code == 403

    def test_admin_ne_peut_pas_supprimer_un_template_d_un_autre_organisme(
        self, service, template_exemple, utilisateur_admin, autre_utilisateur_admin, suivi_documents
    ):
        """L'Admin ne peut pas supprimer un modèle d'un organisme différent"""
        template = service.creer_template(template_exemple, utilisateur_admin)
        suivi_documents.suivre_document("session_templates", template.id)

        with pytest.raises(HTTPException) as exc:
            service.supprimer_template(template.id, autre_utilisateur_admin)

        assert exc.value.status_code == 404

    def test_admin_ne_peut_pas_supprimer_un_template_global(self, service, template_global, utilisateur_admin, utilisateur_superadmin, suivi_documents):
        """L'Admin ne peut pas SUPPRIMER les modèles globaux (org_id=None) : réservé au SuperAdmin"""
        # Le SuperAdmin crée un modèle global
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        suivi_documents.suivre_document("session_templates", global_tmpl.id)

        # L'Admin tente de le supprimer
        with pytest.raises(HTTPException) as exc:
            service.supprimer_template(global_tmpl.id, utilisateur_admin)

        assert exc.value.status_code == 403
        assert "globaux" in exc.value.detail.lower()

    def test_superadmin_peut_supprimer_un_template_global(self, service, template_global, utilisateur_superadmin, suivi_documents):
        """Le SuperAdmin peut SUPPRIMER les modèles globaux"""
        # Le SuperAdmin crée un modèle global
        global_tmpl = service.creer_template(template_global, utilisateur_superadmin)
        template_id = global_tmpl.id

        # Le SuperAdmin le supprime
        result = service.supprimer_template(template_id, utilisateur_superadmin)
        assert "supprimé" in result["message"].lower()

        # Vérifie qu'il a bien disparu
        with pytest.raises(HTTPException) as exc:
            service.obtenir_template(template_id, utilisateur_superadmin)
        assert exc.value.status_code == 404
