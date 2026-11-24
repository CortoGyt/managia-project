"""Tests d'intégration pour les méthodes du service d'assignation d'administrateur aux organismes."""

import pytest
from app.core.security import hacher_mot_de_passe
from app.crud.users_crud import UserCRUD
from app.models.admin_assignment_model import AdminAssignmentCreate
from app.models.users_model import UserCreate
from app.services.organisme_service import organisme_service
from bson import ObjectId


@pytest.mark.integration
class TestServiceDAssignationDAdmin:
    """Teste les méthodes de liaison d'administrateur du service organisme contre la base de test."""

    @pytest.fixture
    def setup_data(self, doc_tracker):
        """Prépare les données de test : organismes et utilisateurs admin."""
        users_crud = UserCRUD()

        admin_user = UserCreate(
            email="test.admin.for.org@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_admin = users_crud.creer_utilisateur(admin_user)
        admin_id = str(created_admin["_id"])
        doc_tracker.suivre_document("utilisateurs", admin_id)

        org_data = {
            "nom": "Test Admin Org",
            "adresse": "123 Main St",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "admin@testorg.com",
            "org_code": "TESTORG",
        }
        created_org = organisme_service.creer_organisme(org_data)
        org_id = created_org["_id"]
        doc_tracker.suivre_document("organismes", org_id)

        return {
            "admin_id": admin_id,
            "org_id": org_id,
            "admin_email": "test.admin.for.org@test.com",
        }

    def test_lier_un_admin_existant_a_un_organisme(self, setup_data, doc_tracker):
        """Test de liaison d'un admin existant à un organisme."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        result = organisme_service._lier_admin_existant(org_id, admin_id)

        assert result["admin_ids"] == [admin_id]
        assert result["primary_admin_id"] == admin_id

    def test_lier_un_utilisateur_inexistant_echoue(self, setup_data):
        """Test que la liaison d'un utilisateur inexistant échoue."""
        org_id = setup_data["org_id"]
        fake_admin_id = str(ObjectId())

        with pytest.raises(ValueError, match="Administrateur introuvable"):
            organisme_service._lier_admin_existant(org_id, fake_admin_id)

    def test_lier_un_utilisateur_sans_role_admin_echoue(self, setup_data, doc_tracker):
        """Test que la liaison d'un utilisateur sans rôle Admin échoue."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]

        user = UserCreate(
            email="test.forme.user@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Formé"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="User",
        )
        created_user = users_crud.creer_utilisateur(user)
        non_admin_id = str(created_user["_id"])
        doc_tracker.suivre_document("utilisateurs", non_admin_id)

        with pytest.raises(ValueError, match="n'a pas le rôle Admin ou SuperAdmin"):
            organisme_service._lier_admin_existant(org_id, non_admin_id)

    def test_creer_un_nouvel_admin_et_le_lier_a_l_organisme(self, setup_data, doc_tracker):
        """Test de création d'un nouvel admin et de sa liaison à l'organisme."""
        org_id = setup_data["org_id"]

        admin_data = AdminAssignmentCreate(
            mode="create_new",
            email="brandnew.admin@test.com",
            password="BrandNewPass123!",  # pragma: allowlist secret
            prenom="Marc",
            nom="Leblanc",
        )

        result = organisme_service._creer_et_lier_nouvel_admin(org_id, admin_data)

        assert len(result["admin_ids"]) == 1
        assert result["primary_admin_id"] in result["admin_ids"]

        new_admin_id = result["admin_ids"][0]
        doc_tracker.suivre_document("utilisateurs", new_admin_id)

    def test_lier_plusieurs_admins_au_meme_organisme(self, setup_data, doc_tracker):
        """Test de liaison de plusieurs admins au même organisme."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.creer_utilisateur(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        result = organisme_service._lier_admin_existant(org_id, second_admin_id)

        assert len(result["admin_ids"]) == 2
        assert first_admin_id in result["admin_ids"]
        assert second_admin_id in result["admin_ids"]
        assert result["primary_admin_id"] == first_admin_id

    def test_lier_deux_fois_le_meme_admin_ne_cree_pas_de_doublon(self, setup_data):
        """Test qu'une liaison en double du même admin ne crée pas de doublon."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)
        result = organisme_service._lier_admin_existant(org_id, admin_id)

        assert result["admin_ids"].count(admin_id) == 1

    def test_retirer_un_admin_d_un_organisme(self, setup_data, doc_tracker):
        """Test de suppression d'un admin d'un organisme."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin2@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.creer_utilisateur(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        organisme_service._lier_admin_existant(org_id, second_admin_id)

        result = organisme_service.retirer_admin_de_organisme(org_id, first_admin_id)

        assert first_admin_id not in result["admin_ids"]
        assert second_admin_id in result["admin_ids"]
        assert result["primary_admin_id"] == second_admin_id

    def test_retirer_le_dernier_admin_est_bloque(self, setup_data):
        """Test que la suppression du dernier admin est bloquée."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)

        with pytest.raises(ValueError, match="Impossible de retirer le dernier administrateur"):
            organisme_service.retirer_admin_de_organisme(org_id, admin_id)

    def test_transferer_le_role_d_admin_principal(self, setup_data, doc_tracker):
        """Test de transfert du rôle d'admin principal."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin3@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.creer_utilisateur(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        organisme_service._lier_admin_existant(org_id, second_admin_id)

        result = organisme_service.transferer_admin_principal(org_id, second_admin_id)

        assert result["primary_admin_id"] == second_admin_id

    def test_transferer_vers_un_admin_non_lie_echoue(self, setup_data, doc_tracker):
        """Test que le transfert vers un admin non lié échoue."""
        org_id = setup_data["org_id"]
        admin_id = setup_data["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)

        fake_admin_id = str(ObjectId())
        with pytest.raises(ValueError, match="n'est pas lié à l'organisme"):
            organisme_service.transferer_admin_principal(org_id, fake_admin_id)

    def test_lire_les_admins_d_un_organisme(self, setup_data, doc_tracker):
        """Test de récupération de tous les admins d'un organisme."""
        users_crud = UserCRUD()
        org_id = setup_data["org_id"]
        first_admin_id = setup_data["admin_id"]

        second_admin = UserCreate(
            email="second.admin4@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_second = users_crud.creer_utilisateur(second_admin)
        second_admin_id = str(created_second["_id"])
        doc_tracker.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        organisme_service._lier_admin_existant(org_id, second_admin_id)

        admins = organisme_service.obtenir_admins_organisme(org_id)

        assert len(admins) == 2
        primary_admins = []
        for admin in admins:
            if admin.get("is_primary"):
                primary_admins.append(admin)
        assert len(primary_admins) == 1
        assert primary_admins[0]["_id"] == first_admin_id

    def test_lister_les_utilisateurs_eligibles_au_role_d_admin(self, setup_data, doc_tracker):
        """Test de listing des utilisateurs éligibles au rôle d'admin."""
        users_crud = UserCRUD()

        admin_user = UserCreate(
            email="eligible.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_admin = users_crud.creer_utilisateur(admin_user)
        doc_tracker.suivre_document("utilisateurs", str(created_admin["_id"]))

        forme_user = UserCreate(
            email="ineligible.forme@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Formé"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="User",
        )
        created_forme = users_crud.creer_utilisateur(forme_user)
        doc_tracker.suivre_document("utilisateurs", str(created_forme["_id"]))

        eligible = organisme_service.lister_admins_eligibles()

        assert len(eligible) >= 1
        eligible_emails = []
        for admin in eligible:
            eligible_emails.append(admin["email"])
        assert "eligible.admin@test.com" in eligible_emails
        assert "ineligible.forme@test.com" not in eligible_emails
