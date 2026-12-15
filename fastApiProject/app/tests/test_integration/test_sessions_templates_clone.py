"""
Tests d'intégration du clonage d'un template de session en session (SessionTemplateService) :
champs repris du template ou de la requête, visibilité par organisme, refus et rôle requis.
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


def _utilisateur(roles, org_id, suivi_documents):
    """Insère un compte dans l'organisme donné et renvoie son UserDisplay."""
    donnees = {
        "email": f"template.clone.{ObjectId()}@test.com",
        "prenom": "Test",
        "nom": "Clone",
        "is_active": True,
        "roles": roles,
        "organism_id": org_id,
        "matricule": f"TEST-{ObjectId()}",
        "created_at": datetime.now(timezone.utc),
    }
    resultat = MongoAccess().users_db.insert_one(donnees)
    suivi_documents.suivre_document("utilisateurs", resultat.inserted_id)
    donnees["_id"] = str(resultat.inserted_id)
    return UserDisplay(**donnees)


@pytest.fixture
def template_service():
    return SessionTemplateService()


@pytest.fixture
def org_id(db_organisme_factory):
    return str(db_organisme_factory(org_code="TESTORG1")["_id"])


@pytest.fixture
def other_org_id(db_organisme_factory):
    return str(db_organisme_factory(org_code="TESTORG2")["_id"])


@pytest.fixture
def utilisateur_superadmin(org_id, suivi_documents):
    return _utilisateur(["SuperAdmin"], org_id, suivi_documents)


@pytest.fixture
def utilisateur_admin(org_id, suivi_documents):
    return _utilisateur(["Admin"], org_id, suivi_documents)


@pytest.fixture
def utilisateur_formateur(org_id, suivi_documents):
    return _utilisateur(["Formateur"], org_id, suivi_documents)


@pytest.fixture
def formateur_other_org(other_org_id, suivi_documents):
    return _utilisateur(["Formateur"], other_org_id, suivi_documents)


@pytest.fixture
def utilisateur_forme(org_id, suivi_documents):
    return _utilisateur(["Formé"], org_id, suivi_documents)


@pytest.fixture
def template_avec_duree(template_service, org_id, utilisateur_superadmin, suivi_documents):
    """Template de l'organisme, d'une durée par défaut de 60 minutes."""
    template = template_service.creer_template(
        SessionTemplateCreate(
            name="60-minute Video Template",
            description="Video content for 1 hour",
            template_type=TemplateType.VIDEO_COURSE,
            model_allocation=["mistral-small", "dall-e-3"],
            default_duration=60,
            organization_id=org_id,
        ),
        utilisateur_superadmin,
    )
    suivi_documents.suivre_document("session_templates", template.id)
    return template


@pytest.fixture
def template_global(template_service, utilisateur_superadmin, suivi_documents):
    """Template global (organization_id=None)."""
    template = template_service.creer_template(
        SessionTemplateCreate(
            name="Global 30-minute Template",
            description="Global template for all orgs",
            template_type=TemplateType.TEXT_COURSE,
            model_allocation=["mistral-small"],
            default_duration=30,
            organization_id=None,
        ),
        utilisateur_superadmin,
    )
    suivi_documents.suivre_document("session_templates", template.id)
    return template


@pytest.fixture
def groupe_avec_formateur(org_id, utilisateur_formateur, utilisateur_admin, suivi_documents):
    """Groupe de l'organisme dont le formateur est membre."""
    group_service = GroupService()
    groupe = group_service.creer_groupe(
        GroupCreate(name="Test Group for Clone", description="Group for clone tests", organism_id=org_id)
    )
    suivi_documents.suivre_document("groupe", groupe.id)
    group_service.ajouter_membre(str(groupe.id), str(utilisateur_formateur.id), utilisateur_admin)
    return groupe


def _requete(groupe, formateur, **champs):
    return CloneSessionTemplateRequest(
        group_id=str(groupe.id),
        formateur_id=str(formateur.id),
        start_time=champs.pop("start_time", datetime.now(timezone.utc) + timedelta(hours=1)),
        **champs,
    )


class TestClonageDeTemplateEnSession:

    def test_clonage_reussi_reprend_les_champs_du_template_et_de_la_requete(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        debut = datetime.now(timezone.utc) + timedelta(hours=1)

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id),
            _requete(groupe_avec_formateur, utilisateur_formateur, start_time=debut),
            utilisateur_formateur,
        )
        suivi_documents.suivre_document("sessions", result.id)

        assert isinstance(result, SessionDisplay)
        assert result.model_allocation == ["mistral-small", "dall-e-3"]
        assert result.source_template_id == str(template_avec_duree.id)
        assert result.session_name == template_avec_duree.name
        assert result.group_id == str(groupe_avec_formateur.id)
        assert result.formateur_id == str(utilisateur_formateur.id)
        assert result.start_time == debut
        assert result.end_time == debut + timedelta(minutes=60)

    def test_heure_de_fin_explicite_prevaut_sur_la_duree_par_defaut(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        debut = datetime.now(timezone.utc) + timedelta(hours=1)
        fin = debut + timedelta(minutes=120)

        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id),
            _requete(groupe_avec_formateur, utilisateur_formateur, start_time=debut, end_time=fin),
            utilisateur_formateur,
        )
        suivi_documents.suivre_document("sessions", result.id)

        assert result.end_time == fin

    def test_nom_et_description_personnalises_prevalent_sur_ceux_du_template(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        result = template_service.cloner_template_dans_session(
            str(template_avec_duree.id),
            _requete(
                groupe_avec_formateur,
                utilisateur_formateur,
                session_name="Custom Session Name",
                description="Custom description for this session",
            ),
            utilisateur_formateur,
        )
        suivi_documents.suivre_document("sessions", result.id)

        assert result.session_name == "Custom Session Name"
        assert result.description == "Custom description for this session"

    def test_clonage_refuse_si_le_template_est_introuvable(
        self, template_service, utilisateur_formateur, groupe_avec_formateur
    ):
        with pytest.raises(HTTPException) as erreur:
            template_service.cloner_template_dans_session(
                str(ObjectId()), _requete(groupe_avec_formateur, utilisateur_formateur), utilisateur_formateur
            )

        assert erreur.value.status_code == 404

    def test_clonage_refuse_si_le_template_n_est_pas_visible(
        self, template_service, template_avec_duree, formateur_other_org, groupe_avec_formateur
    ):
        """Template privé d'un autre organisme : il n'existe pas pour l'appelant."""
        with pytest.raises(HTTPException) as erreur:
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id),
                _requete(groupe_avec_formateur, formateur_other_org),
                formateur_other_org,
            )

        assert erreur.value.status_code == 404

    def test_clonage_d_un_template_global_reussit_depuis_tout_organisme(
        self, template_service, template_global, utilisateur_formateur, groupe_avec_formateur, suivi_documents
    ):
        result = template_service.cloner_template_dans_session(
            str(template_global.id), _requete(groupe_avec_formateur, utilisateur_formateur), utilisateur_formateur
        )
        suivi_documents.suivre_document("sessions", result.id)

        assert result.source_template_id == str(template_global.id)
        assert result.model_allocation == ["mistral-small"]

    def test_clonage_refuse_si_le_groupe_n_existe_pas(
        self, template_service, template_avec_duree, utilisateur_formateur
    ):
        requete = CloneSessionTemplateRequest(
            group_id=str(ObjectId()),
            formateur_id=str(utilisateur_formateur.id),
            start_time=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        with pytest.raises(HTTPException) as erreur:
            template_service.cloner_template_dans_session(str(template_avec_duree.id), requete, utilisateur_formateur)

        assert erreur.value.status_code == 404

    def test_clonage_refuse_si_le_formateur_n_existe_pas(
        self, template_service, template_avec_duree, groupe_avec_formateur, utilisateur_admin
    ):
        requete = CloneSessionTemplateRequest(
            group_id=str(groupe_avec_formateur.id),
            formateur_id=str(ObjectId()),
            start_time=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        with pytest.raises(HTTPException) as erreur:
            template_service.cloner_template_dans_session(str(template_avec_duree.id), requete, utilisateur_admin)

        assert erreur.value.status_code == 404

    def test_clonage_refuse_si_la_fin_n_est_pas_apres_le_debut(
        self, template_service, template_avec_duree, utilisateur_formateur, groupe_avec_formateur
    ):
        debut = datetime.now(timezone.utc) + timedelta(hours=1)

        with pytest.raises(ValidationError):
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id),
                _requete(
                    groupe_avec_formateur, utilisateur_formateur, start_time=debut, end_time=debut - timedelta(minutes=10)
                ),
                utilisateur_formateur,
            )

    def test_clonage_interdit_a_un_forme(
        self, template_service, template_avec_duree, utilisateur_forme, utilisateur_formateur, groupe_avec_formateur
    ):
        """Même en assignant la session à un formateur valide, un Formé ne peut pas cloner."""
        with pytest.raises(HTTPException) as erreur:
            template_service.cloner_template_dans_session(
                str(template_avec_duree.id), _requete(groupe_avec_formateur, utilisateur_formateur), utilisateur_forme
            )

        assert erreur.value.status_code == 403
