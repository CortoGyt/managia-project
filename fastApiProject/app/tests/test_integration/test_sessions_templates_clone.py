"""
Tests d'intégration pour la fonctionnalité de clonage de SessionTemplate en Session.
Teste le clonage de modèles en instances de Session réelles, avec cloisonnement
par organisme et validation.
"""

from datetime import datetime, timedelta, timezone

import pytest
from app.connector.connectorBDD import MongoAccess
from app.models.group_model import GroupCreate
from app.models.session_model import SessionDisplay
from app.models.session_template_model import (
    CloneSessionTemplateRequest,
    SessionTemplateCreate,
    TemplateType,
)
from app.models.users_model import UserDisplay
from app.services.group_service import GroupService
from app.services.session_template_service import SessionTemplateService
from bson import ObjectId
from fastapi import HTTPException
from pydantic_core import ValidationError


@pytest.fixture
def template_service():
    """Initialise le service pour le test"""
    return SessionTemplateService()


@pytest.fixture
def group_service():
    """Initialise le service de groupe pour le test"""
    return GroupService()


@pytest.fixture
def org_id(doc_tracker):
    """Crée un ID d'organisme pour le test"""
    mongo = MongoAccess()
    org_data = {
        "name": f"Test Org {ObjectId()}",
        "slug": f"test-org-{ObjectId()}",
        "type": "university",
        "org_code": "TESTORG1",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.organismes_db.insert_one(org_data)
    doc_tracker.suivre_document("organismes", result.inserted_id)
    return str(result.inserted_id)


@pytest.fixture
def other_org_id(doc_tracker):
    """Crée un ID d'organisme différent"""
    mongo = MongoAccess()
    org_data = {
        "name": f"Other Org {ObjectId()}",
        "slug": f"other-org-{ObjectId()}",
        "type": "university",
        "org_code": "TESTORG2",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.organismes_db.insert_one(org_data)
    doc_tracker.suivre_document("organismes", result.inserted_id)
    return str(result.inserted_id)


@pytest.fixture
def superadmin_user(org_id, doc_tracker):
    """Crée un utilisateur SuperAdmin en base"""
    mongo = MongoAccess()
    user_data = {
        "email": f"superadmin_{ObjectId()}@test.com",
        "prenom": "Super",
        "nom": "Admin",
        "is_active": True,
        "roles": ["SuperAdmin"],
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def admin_user(org_id, doc_tracker):
    """Crée un utilisateur Admin dans l'organisme"""
    mongo = MongoAccess()
    user_data = {
        "email": f"admin_{ObjectId()}@test.com",
        "prenom": "Admin",
        "nom": "User",
        "is_active": True,
        "roles": ["Admin"],
        "organism_id": org_id,
        "matricule": "TEST-XX-002",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def formateur_user(org_id, doc_tracker):
    """Crée un utilisateur Formateur"""
    mongo = MongoAccess()
    user_data = {
        "email": f"formateur_{ObjectId()}@test.com",
        "prenom": "Formateur",
        "nom": "Test",
        "is_active": True,
        "roles": ["Formateur"],
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def formateur_other_org(other_org_id, doc_tracker):
    """Crée un Formateur dans un organisme différent"""
    mongo = MongoAccess()
    user_data = {
        "email": f"formateur_other_{ObjectId()}@test.com",
        "prenom": "Formateur",
        "nom": "Other",
        "is_active": True,
        "roles": ["Formateur"],
        "organism_id": other_org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def forme_user(org_id, doc_tracker):
    """Crée un utilisateur Formé (élève) - ne devrait PAS avoir accès au clonage/à la création de session"""
    mongo = MongoAccess()
    user_data = {
        "email": f"forme_{ObjectId()}@test.com",
        "prenom": "Formé",
        "nom": "Student",
        "is_active": True,
        "roles": ["Formé"],
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.now(timezone.utc),
    }
    result = mongo.users_db.insert_one(user_data)
    user_data["_id"] = str(result.inserted_id)
    doc_tracker.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def template_with_duration(template_service, org_id, superadmin_user, doc_tracker):
    """Crée un modèle avec default_duration=60 minutes"""
    template_data = SessionTemplateCreate(
        name="60-minute Video Template",
        description="Video content for 1 hour",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["mistral-small", "dall-e-3"],
        default_duration=60,
        organization_id=org_id,
    )
    template = template_service.creer_template(template_data, superadmin_user)
    doc_tracker.suivre_document("session_templates", template.id)
    return template


@pytest.fixture
def global_template(template_service, superadmin_user, doc_tracker):
    """Crée un modèle global (organization_id=None)"""
    template_data = SessionTemplateCreate(
        name="Global 30-minute Template",
        description="Global template for all orgs",
        template_type=TemplateType.TEXT_COURSE,
        model_allocation=["mistral-small"],
        default_duration=30,
        organization_id=None,
    )
    template = template_service.creer_template(template_data, superadmin_user)
    doc_tracker.suivre_document("session_templates", template.id)
    return template


@pytest.fixture
def group_with_formateur(group_service, org_id, formateur_user, admin_user, doc_tracker):
    """Crée un groupe avec le formateur comme membre"""
    group_data = GroupCreate(
        name="Test Group for Clone",
        description="Group for clone tests",
        organism_id=org_id,
    )
    group = group_service.creer_groupe(group_data)
    doc_tracker.suivre_document("groupe", group.id)
    group_service.ajouter_membre(str(group.id), str(formateur_user.id), admin_user)
    return group


class TestClonageDeTemplateEnSession:
    """Teste le clonage de SessionTemplates en Sessions"""

    def test_clonage_reussi_reprend_les_champs_du_template_et_de_la_requete(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test de clonage réussi : crée une session avec les champs du modèle + les champs de la requête"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Vérifie que le résultat est une véritable Session
        assert result is not None
        assert isinstance(result, SessionDisplay)
        assert result.id is not None

        # Vérifie que les champs du modèle sont copiés vers la session
        assert result.model_allocation == template_with_duration.model_allocation
        assert result.source_template_id == str(template_with_duration.id)

        # Vérifie les champs de la requête dans la session
        assert result.group_id == str(group_with_formateur.id)
        assert result.formateur_id == str(formateur_user.id)
        assert result.start_time == start_time

        # Vérifie que end_time est dérivé de default_duration (60 min)
        expected_end_time = start_time + timedelta(minutes=60)
        assert result.end_time == expected_end_time

        # Vérifie que le nom de session est par défaut celui du modèle
        assert result.session_name == template_with_duration.name

        # Suivi pour le nettoyage
        doc_tracker.suivre_document("sessions", result.id)

    def test_heure_de_fin_explicite_prevaut_sur_la_duree_par_defaut(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test que le clonage avec un end_time explicite prévaut sur default_duration"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        explicit_end_time = start_time + timedelta(minutes=120)  # 2 heures, pas 60

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            end_time=explicit_end_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Vérifie que le end_time explicite est utilisé, et non dérivé
        assert result.end_time == explicit_end_time
        assert result.end_time != (start_time + timedelta(minutes=60))

        doc_tracker.suivre_document("sessions", result.id)

    def test_nom_personnalise_prevaut_sur_celui_du_template(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test que le clonage avec un session_name personnalisé prévaut sur le nom du modèle"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        custom_name = "Custom Session Name"

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            session_name=custom_name,
        )

        result = template_service.cloner_template_dans_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Vérifie que le nom personnalisé est utilisé
        assert result.session_name == custom_name
        assert result.session_name != template_with_duration.name

        doc_tracker.suivre_document("sessions", result.id)

    def test_description_personnalisee_prevaut_sur_celle_du_template(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test que le clonage avec une description personnalisée prévaut sur celle du modèle"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        custom_desc = "Custom description for this session"

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            description=custom_desc,
        )

        result = template_service.cloner_template_dans_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Vérifie que la description personnalisée est utilisée
        assert result.description == custom_desc
        assert result.description != template_with_duration.description

        doc_tracker.suivre_document("sessions", result.id)

    def test_clonage_refuse_si_le_template_est_introuvable(
        self, template_service, formateur_user, group_with_formateur
    ):
        """Test que le clonage échoue si le modèle est introuvable"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        fake_template_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                fake_template_id, clone_request, formateur_user
            )

        assert exc_info.value.status_code == 404

    def test_clonage_refuse_si_le_template_n_est_pas_visible(
        self, template_service, template_with_duration, org_id, formateur_other_org, group_with_formateur
    ):
        """Test que le clonage échoue si le modèle n'est pas visible (organisme différent, non global)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_other_org.id),
            start_time=start_time,
        )

        # formateur_other_org est dans un organisme différent, le modèle est dans l'organisme d'origine (pas global)
        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_with_duration.id), clone_request, formateur_other_org
            )

        assert exc_info.value.status_code == 404

    def test_clonage_d_un_template_global_reussit_depuis_tout_organisme(
        self, template_service, global_template, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test que le clonage réussit lors du clonage d'un modèle global depuis n'importe quel organisme"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(global_template.id), clone_request, formateur_user
        )

        # Vérifie que le modèle global a été cloné avec succès
        assert result.source_template_id == str(global_template.id)
        assert result.model_allocation == global_template.model_allocation

        doc_tracker.suivre_document("sessions", result.id)

    def test_clonage_refuse_si_le_groupe_n_existe_pas(
        self, template_service, template_with_duration, formateur_user, doc_tracker
    ):
        """Test que le clonage échoue si group_id n'existe pas (délégué à creer_session)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        fake_group_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=fake_group_id,
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_with_duration.id), clone_request, formateur_user
            )

        # Devrait lever un 404 depuis creer_session (groupe introuvable)
        assert exc_info.value.status_code == 404

    def test_clonage_refuse_si_le_formateur_n_existe_pas(
        self, template_service, template_with_duration, group_with_formateur, admin_user, doc_tracker
    ):
        """Test que le clonage échoue si formateur_id n'existe pas (délégué à creer_session)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        fake_formateur_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=fake_formateur_id,
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_with_duration.id), clone_request, admin_user
            )

        # Devrait lever un 404 depuis creer_session (utilisateur introuvable)
        assert exc_info.value.status_code == 404

    def test_clonage_refuse_si_la_fin_n_est_pas_apres_le_debut(
        self, template_service, template_with_duration, formateur_user, group_with_formateur
    ):
        """Test que le clonage échoue si end_time <= start_time (intercepté au niveau de la validation Pydantic)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        invalid_end_time = start_time - timedelta(minutes=10)  # Avant le début

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
            end_time=invalid_end_time,
        )

        with pytest.raises(ValidationError):
            template_service.cloner_template_dans_session(
                str(template_with_duration.id), clone_request, formateur_user
            )

    def test_identifiant_du_template_source_est_renseigne(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test que source_template_id est défini à la création et ne peut pas être None"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Vérifie que source_template_id est défini et correct
        assert result.source_template_id is not None
        assert result.source_template_id == str(template_with_duration.id)

        doc_tracker.suivre_document("sessions", result.id)

    def test_session_clonee_reprend_l_allocation_de_modeles_du_template(
        self, template_service, template_with_duration, formateur_user, group_with_formateur, doc_tracker
    ):
        """Test que la session clonée possède le model_allocation du modèle"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_with_duration.id), clone_request, formateur_user
        )

        # Vérifie que model_allocation correspond à celui du modèle
        assert result.model_allocation == template_with_duration.model_allocation
        assert "mistral-small" in result.model_allocation
        assert "dall-e-3" in result.model_allocation

        doc_tracker.suivre_document("sessions", result.id)

    def test_clonage_interdit_a_un_forme(
        self, template_service, template_with_duration, forme_user, formateur_user, group_with_formateur
    ):
        """Test que le clonage est interdit pour un utilisateur Formé (aucun accès au clonage/à la création de session)."""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(group_with_formateur.id),
            formateur_id=str(formateur_user.id),
            start_time=start_time,
        )

        # forme_user est l'appelant : un Formé ne devrait jamais pouvoir cloner un modèle,
        # même en assignant la session à un formateur valide
        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_with_duration.id), clone_request, forme_user
            )

        assert exc_info.value.status_code == 403
