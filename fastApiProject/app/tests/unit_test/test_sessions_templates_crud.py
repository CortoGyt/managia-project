"""
Tests unitaires pour les opérations CRUD de SessionTemplate (sur la base de test).
Teste la couche CRUD pure, sans logique de service ni contrôle d'accès.
"""

import time
from datetime import timezone

import pytest
from app.crud.session_templates_crud import SessionTemplateCRUD
from app.models.session_template_model import (
    SessionTemplateCreate,
    SessionTemplateUpdate,
    TemplateType,
)
from bson import ObjectId


class TestCrudDesTemplatesDeSession:

    @pytest.fixture
    def crud(self):
        return SessionTemplateCRUD()

    @pytest.fixture
    def template_exemple(self):
        return SessionTemplateCreate(
            name="Python 101 Video Template",
            description="Intro to Python with video content",
            template_type=TemplateType.VIDEO_COURSE,
            model_allocation=["gpt-4", "claude-3"],
            default_duration=120,
            organization_id=str(ObjectId()),
        )

    def test_creation_stocke_tous_les_champs(self, crud, template_exemple, suivi_documents):
        cree = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", cree["_id"])

        assert "_id" in cree
        assert cree["name"] == template_exemple.name
        assert cree["description"] == template_exemple.description
        assert cree["template_type"] == template_exemple.template_type
        assert cree["model_allocation"] == template_exemple.model_allocation
        assert cree["default_duration"] == template_exemple.default_duration
        assert cree["organization_id"] == template_exemple.organization_id
        assert "created_at" in cree
        assert "updated_at" in cree

    def test_lecture_par_id(self, crud, template_exemple, suivi_documents):
        cree = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", cree["_id"])

        relu = crud.obtenir_template(str(cree["_id"]))

        assert relu["_id"] == cree["_id"]
        assert relu["name"] == template_exemple.name

    def test_lecture_d_un_id_inexistant_renvoie_none(self, crud):
        assert crud.obtenir_template(str(ObjectId())) is None

    def test_liste_filtree_par_organisme(self, crud, template_exemple, suivi_documents):
        organisme = template_exemple.organization_id
        premier = crud.creer_template(template_exemple.model_copy(update={"name": "Template 1"}))
        second = crud.creer_template(template_exemple.model_copy(update={"name": "Template 2"}))
        # Un template d'un autre organisme : il ne doit pas être renvoyé
        autre = crud.creer_template(
            template_exemple.model_copy(update={"name": "Other Org Template", "organization_id": str(ObjectId())})
        )
        for document in (premier, second, autre):
            suivi_documents.suivre_document("session_templates", document["_id"])

        resultats = crud.obtenir_tous_les_templates({"organization_id": organisme})

        trouves = set()
        for template in resultats:
            trouves.add((template["name"], template["organization_id"]))
        assert len(resultats) == 2
        assert trouves == {("Template 1", organisme), ("Template 2", organisme)}

    def test_liste_triee_du_plus_recent_au_plus_ancien(self, crud, template_exemple, suivi_documents):
        organisme = template_exemple.organization_id
        ancien = crud.creer_template(template_exemple.model_copy(update={"name": "First"}))
        suivi_documents.suivre_document("session_templates", ancien["_id"])
        time.sleep(0.1)  # Garantit des horodatages différents
        recent = crud.creer_template(template_exemple.model_copy(update={"name": "Second"}))
        suivi_documents.suivre_document("session_templates", recent["_id"])

        resultats = crud.obtenir_tous_les_templates({"organization_id": organisme})

        assert resultats[0]["name"] == "Second"
        assert resultats[1]["name"] == "First"

    def test_modification_des_champs(self, crud, template_exemple, suivi_documents):
        cree = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", cree["_id"])
        modification = SessionTemplateUpdate(
            description="Updated description",
            default_duration=180,
            model_allocation=["gpt-4-turbo"],
        )

        modifie = crud.mettre_a_jour_template(str(cree["_id"]), modification)

        assert modifie["description"] == "Updated description"
        assert modifie["default_duration"] == 180
        assert modifie["model_allocation"] == ["gpt-4-turbo"]
        # Les champs non envoyés restent inchangés
        assert modifie["name"] == template_exemple.name
        assert modifie["template_type"] == template_exemple.template_type

    def test_modification_partielle(self, crud, template_exemple, suivi_documents):
        cree = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", cree["_id"])

        modifie = crud.mettre_a_jour_template(str(cree["_id"]), SessionTemplateUpdate(description="Just description"))

        assert modifie["description"] == "Just description"
        assert modifie["default_duration"] == template_exemple.default_duration

    def test_modification_d_un_id_inexistant_renvoie_none(self, crud):
        modification = SessionTemplateUpdate(description="New desc")
        assert crud.mettre_a_jour_template(str(ObjectId()), modification) is None

    def test_suppression(self, crud, template_exemple, suivi_documents):
        cree = crud.creer_template(template_exemple)
        # Suivi même si le test supprime le template : il reste nettoyé si le test échoue avant
        suivi_documents.suivre_document("session_templates", cree["_id"])
        identifiant = str(cree["_id"])

        assert crud.supprimer_template(identifiant) is True
        assert crud.obtenir_template(identifiant) is None

    def test_suppression_d_un_id_inexistant_renvoie_false(self, crud):
        assert crud.supprimer_template(str(ObjectId())) is False

    def test_date_de_modification_change_apres_modification(self, crud, template_exemple, suivi_documents):
        cree = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", cree["_id"])

        date_initiale = cree["updated_at"]
        if date_initiale.tzinfo is None:
            date_initiale = date_initiale.replace(tzinfo=timezone.utc)

        time.sleep(0.1)  # Garantit une différence d'horodatage

        modifie = crud.mettre_a_jour_template(str(cree["_id"]), SessionTemplateUpdate(description="New desc"))

        date_modifiee = modifie["updated_at"]
        if date_modifiee.tzinfo is None:
            date_modifiee = date_modifiee.replace(tzinfo=timezone.utc)
        # On vérifie que la date a été réécrite, pas qu'elle a augmenté : sous WSL2,
        # l'horloge peut reculer pendant le test. MongoDB arrondit à la milliseconde.
        date_initiale_en_base = date_initiale.replace(microsecond=date_initiale.microsecond // 1000 * 1000)
        assert date_modifiee != date_initiale_en_base
