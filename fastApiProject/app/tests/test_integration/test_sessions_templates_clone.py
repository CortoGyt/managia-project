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
def org_id(suivi_documents):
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
    suivi_documents.suivre_document("organismes", result.inserted_id)
    return str(result.inserted_id)


@pytest.fixture
def other_org_id(suivi_documents):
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
    suivi_documents.suivre_document("organismes", result.inserted_id)
    return str(result.inserted_id)


@pytest.fixture
def utilisateur_superadmin(org_id, suivi_documents):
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
    suivi_documents.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def utilisateur_admin(org_id, suivi_documents):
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
    suivi_documents.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def utilisateur_formateur(org_id, suivi_documents):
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
    suivi_documents.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def formateur_other_org(other_org_id, suivi_documents):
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
    suivi_documents.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def utilisateur_forme(org_id, suivi_documents):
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
    suivi_documents.suivre_document("utilisateurs", result.inserted_id)
    return UserDisplay(**user_data)


@pytest.fixture
def template_avec_duree(template_service, org_id, utilisateur_superadmin, suivi_documents):
    """Crée un modèle avec default_duration=60 minutes"""
    template_data = SessionTemplateCreate(
        name="60-minute Video Template",
        description="Video content for 1 hour",
        template_type=TemplateType.VIDEO_COURSE,
        model_allocation=["mistral-small", "dall-e-3"],
        default_duration=60,
        organization_id=org_id,
    )
    template = template_service.creer_template(template_data, utilisateur_superadmin)
    suivi_documents.suivre_document("session_templates", template.id)
    return template


@pytest.fixture
def template_global(template_service, utilisateur_superadmin, suivi_documents):
    """Crée un modèle global (organization_id=None)"""
    template_data = SessionTemplateCreate(
        name="Global 30-minute Template",
        description="Global template for all orgs",
        template_type=TemplateType.TEXT_COURSE,
        model_allocation=["mistral-small"],
        default_duration=30,
        organization_id=None,
    )
    template = template_service.creer_template(template_data, utilisateur_superadmin)
    suivi_documents.suivre_document("session_templates", template.id)
    return template


@pytest.fixture
def groupe_avec_formateur(group_service, org_id, utilisateur_formateur, utilisateur_admin, suivi_documents):
    """Crée un groupe avec le formateur comme membre"""
    group_data = GroupCreate(
        name="Test Group for Clone",
        description="Group for clone tests",
        organism_id=org_id,
    )
    group = group_service.creer_groupe(group_data)
    suivi_documents.suivre_document("groupe", group.id)
    group_service.ajouter_membre(str(group.id), str(utilisateur_formateur.id), utilisateur_admin)
    return group


class TestClonageDeTemplateEnSession:
    """Teste le clonage de SessionTemplates en Sessions"""

    def test_clonage_reussi_reprend_les_champs_du_template_et_de_la_requete(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test de clonage réussi : crée une session avec les champs du modèle + les champs de la requête"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id), clone_request, utilisateur_formateur
        )

        # Vérifie que le résultat est une véritable Session
        assert result is not None
        assert isinstance(result, SessionDisplay)
        assert result.id is not None

        # Vérifie que les champs du modèle sont copiés vers la session
        assert result.model_allocation == template_avec_duree.model_allocation
        assert result.source_template_id == str(template_avec_duree.id)

        # Vérifie les champs de la requête dans la session
        assert result.group_id == str(groupe_avec_formateur.id)
        assert result.formateur_id == str(utilisateur_formateur.id)
        assert result.start_time == start_time

        # Vérifie que end_time est dérivé de default_duration (60 min)
        expected_end_time = start_time + timedelta(minutes=60)
        assert result.end_time == expected_end_time

        # Vérifie que le nom de session est par défaut celui du modèle
        assert result.session_name == template_avec_duree.name

        # Suivi pour le nettoyage
        suivi_documents.suivre_document("sessions", result.id)

    def test_heure_de_fin_explicite_prevaut_sur_la_duree_par_defaut(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test que le clonage avec un end_time explicite prévaut sur default_duration"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        explicit_end_time = start_time + timedelta(minutes=120)  # 2 heures, pas 60

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
            end_time=explicit_end_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id), clone_request, utilisateur_formateur
        )

        # Vérifie que le end_time explicite est utilisé, et non dérivé
        assert result.end_time == explicit_end_time
        assert result.end_time != (start_time + timedelta(minutes=60))

        suivi_documents.suivre_document("sessions", result.id)

    def test_nom_personnalise_prevaut_sur_celui_du_template(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test que le clonage avec un session_name personnalisé prévaut sur le nom du modèle"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        custom_name = "Custom Session Name"

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
            session_name=custom_name,
        )

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id), clone_request, utilisateur_formateur
        )

        # Vérifie que le nom personnalisé est utilisé
        assert result.session_name == custom_name
        assert result.session_name != template_avec_duree.name

        suivi_documents.suivre_document("sessions", result.id)

    def test_description_personnalisee_prevaut_sur_celle_du_template(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test que le clonage avec une description personnalisée prévaut sur celle du modèle"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        custom_desc = "Custom description for this session"

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
            description=custom_desc,
        )

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id), clone_request, utilisateur_formateur
        )

        # Vérifie que la description personnalisée est utilisée
        assert result.description == custom_desc
        assert result.description != template_avec_duree.description

        suivi_documents.suivre_document("sessions", result.id)

    def test_clonage_refuse_si_le_template_est_introuvable(
        self, template_service, utilisateur_formateur, groupe_avec_formateur
    ):
        """Test que le clonage échoue si le modèle est introuvable"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        fake_template_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                fake_template_id, clone_request, utilisateur_formateur
            )

        assert exc_info.value.status_code == 404

    def test_clonage_refuse_si_le_template_n_est_pas_visible(
        self, template_service, template_avec_duree, org_id, formateur_other_org, groupe_avec_formateur
    ):
        """Test que le clonage échoue si le modèle n'est pas visible (organisme différent, non global)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(formateur_other_org.id),
            start_time=start_time,
        )

        # formateur_other_org est dans un organisme différent, le modèle est dans l'organisme d'origine (pas global)
        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id), clone_request, formateur_other_org
            )

        assert exc_info.value.status_code == 404

    def test_clonage_d_un_template_global_reussit_depuis_tout_organisme(
        self, template_service, template_global, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test que le clonage réussit lors du clonage d'un modèle global depuis n'importe quel organisme"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_global.id), clone_request, utilisateur_formateur
        )

        # Vérifie que le modèle global a été cloné avec succès
        assert result.source_template_id == str(template_global.id)
        assert result.model_allocation == template_global.model_allocation

        suivi_documents.suivre_document("sessions", result.id)

    def test_clonage_refuse_si_le_groupe_n_existe_pas(
        self, template_service, template_avec_duree, utilisateur_formateur, suivi_documents
    ):
        """Test que le clonage échoue si group_id n'existe pas (délégué à creer_session)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        fake_group_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=fake_group_id,
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id), clone_request, utilisateur_formateur
            )

        # Devrait lever un 404 depuis creer_session (groupe introuvable)
        assert exc_info.value.status_code == 404

    def test_clonage_refuse_si_le_formateur_n_existe_pas(
        self, template_service, template_avec_duree, groupe_avec_formateur, utilisateur_admin, suivi_documents
    ):
        """Test que le clonage échoue si formateur_id n'existe pas (délégué à creer_session)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        fake_formateur_id = str(ObjectId())

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=fake_formateur_id,
            start_time=start_time,
        )

        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id), clone_request, utilisateur_admin
            )

        # Devrait lever un 404 depuis creer_session (utilisateur introuvable)
        assert exc_info.value.status_code == 404

    def test_clonage_refuse_si_la_fin_n_est_pas_apres_le_debut(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur
    ):
        """Test que le clonage échoue si end_time <= start_time (intercepté au niveau de la validation Pydantic)"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        invalid_end_time = start_time - timedelta(minutes=10)  # Avant le début

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
            end_time=invalid_end_time,
        )

        with pytest.raises(ValidationError):
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id), clone_request, utilisateur_formateur
            )

    def test_identifiant_du_template_source_est_renseigne(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test que source_template_id est défini à la création et ne peut pas être None"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id), clone_request, utilisateur_formateur
        )

        # Vérifie que source_template_id est défini et correct
        assert result.source_template_id is not None
        assert result.source_template_id == str(template_avec_duree.id)

        suivi_documents.suivre_document("sessions", result.id)

    def test_session_clonee_reprend_l_allocation_de_modeles_du_template(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        """Test que la session clonée possède le model_allocation du modèle"""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id), clone_request, utilisateur_formateur
        )

        # Vérifie que model_allocation correspond à celui du modèle
        assert result.model_allocation == template_avec_duree.model_allocation
        assert "mistral-small" in result.model_allocation
        assert "dall-e-3" in result.model_allocation

        suivi_documents.suivre_document("sessions", result.id)

    def test_clonage_interdit_a_un_forme(
        self, template_service, template_avec_duree, utilisateur_forme, utilisateur_formateur, groupe_avec_formateur
    ):
        """Test que le clonage est interdit pour un utilisateur Formé (aucun accès au clonage/à la création de session)."""
        start_time = datetime.now(timezone.utc) + timedelta(hours=1)

        clone_request = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(utilisateur_formateur.id),
            start_time=start_time,
        )

        # utilisateur_forme est l'appelant : un Formé ne devrait jamais pouvoir cloner un modèle,
        # même en assignant la session à un formateur valide
        with pytest.raises(HTTPException) as exc_info:
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id), clone_request, utilisateur_forme
            )

        assert exc_info.value.status_code == 403
