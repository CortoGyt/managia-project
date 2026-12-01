"""
Tests unitaires pour les opérations CRUD de SessionTemplate.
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
    """Teste les opérations de SessionTemplateCRUD"""

    @pytest.fixture
    def crud(self):
        """Initialise le CRUD pour le test"""
        return SessionTemplateCRUD()

    @pytest.fixture
    def template_exemple(self):
        """Crée des données de modèle d'exemple"""
        return SessionTemplateCreate(
            name="Python 101 Video Template",
            description="Intro to Python with video content",
            template_type=TemplateType.VIDEO_COURSE,
            model_allocation=["gpt-4", "claude-3"],
            default_duration=120,
            organization_id=str(ObjectId()),
        )

    def test_creation_stocke_tous_les_champs(self, crud, template_exemple, suivi_documents):
        """Test que la création d'un modèle stocke correctement tous les champs"""
        result = crud.creer_template(template_exemple)

        assert result is not None
        assert "_id" in result
        assert result["name"] == template_exemple.name
        assert result["description"] == template_exemple.description
        assert result["template_type"] == template_exemple.template_type
        assert result["model_allocation"] == template_exemple.model_allocation
        assert result["default_duration"] == template_exemple.default_duration
        assert result["organization_id"] == template_exemple.organization_id
        assert "created_at" in result
        assert "updated_at" in result

        # Suivi pour le nettoyage
        suivi_documents.suivre_document("session_templates", result["_id"])

    def test_lecture_par_id(self, crud, template_exemple, suivi_documents):
        """Test de récupération d'un modèle par ID"""
        created = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", created["_id"])

        retrieved = crud.obtenir_template(str(created["_id"]))

        assert retrieved is not None
        assert retrieved["_id"] == created["_id"]
        assert retrieved["name"] == template_exemple.name

    def test_lecture_d_un_id_inexistant_renvoie_none(self, crud):
        """Test que get renvoie None pour un ID inexistant"""
        fake_id = str(ObjectId())
        result = crud.obtenir_template(fake_id)
        assert result is None

    def test_liste_filtree_par_organisme(self, crud, template_exemple, suivi_documents):
        """Test du listing des modèles filtrés par organisme"""
        org_id = template_exemple.organization_id

        # Création de plusieurs modèles
        t1 = template_exemple.model_copy(update={"name": "Template 1"})
        t2 = template_exemple.model_copy(update={"name": "Template 2"})
        created1 = crud.creer_template(t1)
        created2 = crud.creer_template(t2)
        suivi_documents.suivre_document("session_templates", created1["_id"])
        suivi_documents.suivre_document("session_templates", created2["_id"])

        # Création d'un modèle dans un organisme différent (ne devrait pas être renvoyé)
        other_org = template_exemple.model_copy(
            update={
                "name": "Other Org Template",
                "organization_id": str(ObjectId()),
            }
        )
        created_other = crud.creer_template(other_org)
        suivi_documents.suivre_document("session_templates", created_other["_id"])

        # Requête par organisme
        results = crud.obtenir_tous_les_templates({"organization_id": org_id})

        assert len(results) == 2
        all_match_org = True
        for t in results:
            if t["organization_id"] != org_id:
                all_match_org = False
                break
        assert all_match_org
        result_names = set()
        for t in results:
            result_names.add(t["name"])
        assert result_names == {"Template 1", "Template 2"}

    def test_liste_triee_du_plus_recent_au_plus_ancien(self, crud, template_exemple, suivi_documents):
        """Test que les modèles sont triés par created_at décroissant (les plus récents en premier)"""
        org_id = template_exemple.organization_id
        t1 = template_exemple.model_copy(update={"name": "First"})
        created1 = crud.creer_template(t1)
        suivi_documents.suivre_document("session_templates", created1["_id"])

        time.sleep(0.1)  # Garantit des horodatages différents

        t2 = template_exemple.model_copy(update={"name": "Second"})
        created2 = crud.creer_template(t2)
        suivi_documents.suivre_document("session_templates", created2["_id"])

        results = crud.obtenir_tous_les_templates({"organization_id": org_id})

        # Devrait être trié avec les plus récents en premier
        assert results[0]["name"] == "Second"
        assert results[1]["name"] == "First"

    def test_modification_des_champs(self, crud, template_exemple, suivi_documents):
        """Test de mise à jour des champs d'un modèle"""
        created = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", created["_id"])

        update_data = SessionTemplateUpdate(
            description="Updated description",
            default_duration=180,
            model_allocation=["gpt-4-turbo"],
        )

        updated = crud.mettre_a_jour_template(str(created["_id"]), update_data)

        assert updated is not None
        assert updated["description"] == "Updated description"
        assert updated["default_duration"] == 180
        assert updated["model_allocation"] == ["gpt-4-turbo"]
        # Les champs immuables restent inchangés
        assert updated["name"] == template_exemple.name
        assert updated["template_type"] == template_exemple.template_type

    def test_modification_partielle(self, crud, template_exemple, suivi_documents):
        """Test de mise à jour partielle (certains champs seulement)"""
        created = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", created["_id"])

        # Mise à jour de la description uniquement
        update_data = SessionTemplateUpdate(description="Just description")
        updated = crud.mettre_a_jour_template(str(created["_id"]), update_data)

        assert updated["description"] == "Just description"
        assert updated["default_duration"] == template_exemple.default_duration  # Inchangé

    def test_modification_d_un_id_inexistant_renvoie_none(self, crud):
        """Test que la mise à jour d'un modèle inexistant renvoie None"""
        fake_id = str(ObjectId())
        update_data = SessionTemplateUpdate(description="New desc")
        result = crud.mettre_a_jour_template(fake_id, update_data)
        assert result is None

    def test_suppression(self, crud, template_exemple, suivi_documents):
        """Test de suppression d'un modèle"""
        created = crud.creer_template(template_exemple)
        template_id = str(created["_id"])

        success = crud.supprimer_template(template_id)

        assert success is True
        # Vérifie qu'il a bien disparu
        retrieved = crud.obtenir_template(template_id)
        assert retrieved is None

        # Pas besoin de suivi puisqu'il a été supprimé

    def test_suppression_d_un_id_inexistant_renvoie_false(self, crud):
        """Test que la suppression renvoie False pour un modèle inexistant"""
        fake_id = str(ObjectId())
        result = crud.supprimer_template(fake_id)
        assert result is False

    def test_date_de_modification_change_apres_modification(self, crud, template_exemple, suivi_documents):
        """Test que updated_at change lors d'une mise à jour"""

        created = crud.creer_template(template_exemple)
        suivi_documents.suivre_document("session_templates", created["_id"])

        original_updated_at = created["updated_at"]
        # Normalisation défensive de la conscience du fuseau horaire
        if original_updated_at.tzinfo is None:
            original_updated_at = original_updated_at.replace(tzinfo=timezone.utc)

        time.sleep(0.1)  # Garantit une différence d'horodatage

        update_data = SessionTemplateUpdate(description="New desc")
        updated = crud.mettre_a_jour_template(str(created["_id"]), update_data)

        # Normalisation défensive de la conscience du fuseau horaire
        updated_at = updated["updated_at"]
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        # On vérifie que la date a été réécrite, pas qu'elle a augmenté : sous WSL2,
        # l'horloge peut reculer pendant le test. MongoDB arrondit à la milliseconde.
        original_en_base = original_updated_at.replace(microsecond=original_updated_at.microsecond // 1000 * 1000)
        assert updated_at != original_en_base
