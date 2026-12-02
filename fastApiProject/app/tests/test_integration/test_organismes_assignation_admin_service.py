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
    def preparer_donnees(self, suivi_documents):
        """Prépare les données de test : organismes et utilisateurs admin."""
        users_crud = UserCRUD()

        utilisateur_admin = UserCreate(
            email="test.admin.for.org@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_admin = users_crud.creer_utilisateur(utilisateur_admin)
        admin_id = str(created_admin["_id"])
        suivi_documents.suivre_document("utilisateurs", admin_id)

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
        suivi_documents.suivre_document("organismes", org_id)

        return {
            "admin_id": admin_id,
            "org_id": org_id,
            "admin_email": "test.admin.for.org@test.com",
        }

    def test_lier_un_admin_existant_a_un_organisme(self, preparer_donnees, suivi_documents):
        """Test de liaison d'un admin existant à un organisme."""
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]

        result = organisme_service._lier_admin_existant(org_id, admin_id)

        assert result["admin_ids"] == [admin_id]
        assert result["primary_admin_id"] == admin_id

    def test_lier_un_utilisateur_inexistant_echoue(self, preparer_donnees):
        """Test que la liaison d'un utilisateur inexistant échoue."""
        org_id = preparer_donnees["org_id"]
        fake_admin_id = str(ObjectId())

        with pytest.raises(ValueError, match="Administrateur introuvable"):
            organisme_service._lier_admin_existant(org_id, fake_admin_id)

    def test_lier_un_utilisateur_sans_role_admin_echoue(self, preparer_donnees, suivi_documents):
        """Test que la liaison d'un utilisateur sans rôle Admin échoue."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]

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
        suivi_documents.suivre_document("utilisateurs", non_admin_id)

        with pytest.raises(ValueError, match="n'a pas le rôle Admin ou SuperAdmin"):
            organisme_service._lier_admin_existant(org_id, non_admin_id)

    def test_creer_un_nouvel_admin_et_le_lier_a_l_organisme(self, preparer_donnees, suivi_documents):
        """Test de création d'un nouvel admin et de sa liaison à l'organisme."""
        org_id = preparer_donnees["org_id"]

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
        suivi_documents.suivre_document("utilisateurs", new_admin_id)

    def test_lier_plusieurs_admins_au_meme_organisme(self, preparer_donnees, suivi_documents):
        """Test de liaison de plusieurs admins au même organisme."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        first_admin_id = preparer_donnees["admin_id"]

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
        suivi_documents.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        result = organisme_service._lier_admin_existant(org_id, second_admin_id)

        assert len(result["admin_ids"]) == 2
        assert first_admin_id in result["admin_ids"]
        assert second_admin_id in result["admin_ids"]
        assert result["primary_admin_id"] == first_admin_id

    def test_lier_deux_fois_le_meme_admin_ne_cree_pas_de_doublon(self, preparer_donnees):
        """Test qu'une liaison en double du même admin ne crée pas de doublon."""
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)
        result = organisme_service._lier_admin_existant(org_id, admin_id)

        assert result["admin_ids"].count(admin_id) == 1

    def test_retirer_un_admin_d_un_organisme(self, preparer_donnees, suivi_documents):
        """Test de suppression d'un admin d'un organisme."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        first_admin_id = preparer_donnees["admin_id"]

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
        suivi_documents.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        organisme_service._lier_admin_existant(org_id, second_admin_id)

        result = organisme_service.retirer_admin_de_organisme(org_id, first_admin_id)

        assert first_admin_id not in result["admin_ids"]
        assert second_admin_id in result["admin_ids"]
        assert result["primary_admin_id"] == second_admin_id

    def test_retirer_le_dernier_admin_est_bloque(self, preparer_donnees):
        """Test que la suppression du dernier admin est bloquée."""
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)

        with pytest.raises(ValueError, match="Impossible de retirer le dernier administrateur"):
            organisme_service.retirer_admin_de_organisme(org_id, admin_id)

    def test_transferer_le_role_d_admin_principal(self, preparer_donnees, suivi_documents):
        """Test de transfert du rôle d'admin principal."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        first_admin_id = preparer_donnees["admin_id"]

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
        suivi_documents.suivre_document("utilisateurs", second_admin_id)

        organisme_service._lier_admin_existant(org_id, first_admin_id)
        organisme_service._lier_admin_existant(org_id, second_admin_id)

        result = organisme_service.transferer_admin_principal(org_id, second_admin_id)

        assert result["primary_admin_id"] == second_admin_id

    def test_transferer_vers_un_admin_non_lie_echoue(self, preparer_donnees, suivi_documents):
        """Test que le transfert vers un admin non lié échoue."""
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)

        fake_admin_id = str(ObjectId())
        with pytest.raises(ValueError, match="n'est pas lié à l'organisme"):
            organisme_service.transferer_admin_principal(org_id, fake_admin_id)

    def test_lire_les_admins_d_un_organisme(self, preparer_donnees, suivi_documents):
        """Test de récupération de tous les admins d'un organisme."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        first_admin_id = preparer_donnees["admin_id"]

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
        suivi_documents.suivre_document("utilisateurs", second_admin_id)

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

    def test_lister_les_utilisateurs_eligibles_au_role_d_admin(self, preparer_donnees, suivi_documents):
        """Test de listing des utilisateurs éligibles au rôle d'admin."""
        users_crud = UserCRUD()

        utilisateur_admin = UserCreate(
            email="eligible.admin@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        created_admin = users_crud.creer_utilisateur(utilisateur_admin)
        suivi_documents.suivre_document("utilisateurs", str(created_admin["_id"]))

        utilisateur_forme = UserCreate(
            email="ineligible.forme@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Formé"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="User",
        )
        created_forme = users_crud.creer_utilisateur(utilisateur_forme)
        suivi_documents.suivre_document("utilisateurs", str(created_forme["_id"]))

        eligible = organisme_service.lister_admins_eligibles()

        assert len(eligible) >= 1
        eligible_emails = []
        for admin in eligible:
            eligible_emails.append(admin["email"])
        assert "eligible.admin@test.com" in eligible_emails
        assert "ineligible.forme@test.com" not in eligible_emails


    def test_lier_un_admin_existant_inscrit_l_organisme_sur_son_compte(self, preparer_donnees):
        """Lier un admin existant inscrit l'organisme sur son compte : c'est ce qui lui donne ses droits."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]

        organisme_service._lier_admin_existant(org_id, admin_id)

        compte = users_crud.obtenir_utilisateur(admin_id)
        assert str(compte["organism_id"]) == str(org_id)

    def test_lier_un_admin_deja_rattache_a_un_autre_organisme_echoue(self, preparer_donnees, suivi_documents):
        """Un admin déjà rattaché à un organisme ne peut pas être lié à un second."""
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]
        autre_org = organisme_service.creer_organisme({
            "nom": "Autre Org",
            "adresse": "1 rue de test",
            "ville": "Lyon",
            "code_postal": "69000",
            "contact": "autre@testorg.com",
            "org_code": "AUTREORG",
        })
        autre_org_id = str(autre_org["_id"])
        suivi_documents.suivre_document("organismes", autre_org_id)

        organisme_service._lier_admin_existant(org_id, admin_id)

        with pytest.raises(ValueError, match="déjà rattaché à un autre organisme"):
            organisme_service._lier_admin_existant(autre_org_id, admin_id)
        assert organisme_service.obtenir_organisme(autre_org_id).get("admin_ids", []) == []

    def test_lier_un_superadmin_ne_lui_donne_pas_d_organisme(self, preparer_donnees, suivi_documents):
        """Le SuperAdmin peut figurer dans la liste des admins mais reste sans organisme sur son compte."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        superadmin = UserCreate(
            email="test.superadmin.lie@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["SuperAdmin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Super",
        )
        cree = users_crud.creer_utilisateur(superadmin)
        superadmin_id = str(cree["_id"])
        suivi_documents.suivre_document("utilisateurs", superadmin_id)

        result = organisme_service._lier_admin_existant(org_id, superadmin_id)

        assert superadmin_id in result["admin_ids"]
        assert users_crud.obtenir_utilisateur(superadmin_id).get("organism_id") is None

    def test_retirer_un_admin_efface_l_organisme_de_son_compte(self, preparer_donnees, suivi_documents):
        """Retirer un admin efface l'organisme de son compte ; l'admin restant garde le sien."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        premier_admin_id = preparer_donnees["admin_id"]
        second_admin = UserCreate(
            email="second.admin.retrait@test.com",
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
            is_active=True,
            nom="Test",
            prenom="Admin",
        )
        cree = users_crud.creer_utilisateur(second_admin)
        second_admin_id = str(cree["_id"])
        suivi_documents.suivre_document("utilisateurs", second_admin_id)
        organisme_service._lier_admin_existant(org_id, premier_admin_id)
        organisme_service._lier_admin_existant(org_id, second_admin_id)

        organisme_service.retirer_admin_de_organisme(org_id, premier_admin_id)

        assert users_crud.obtenir_utilisateur(premier_admin_id).get("organism_id") is None
        assert str(users_crud.obtenir_utilisateur(second_admin_id)["organism_id"]) == str(org_id)

    def test_retirer_le_dernier_admin_garde_l_organisme_sur_son_compte(self, preparer_donnees):
        """Le retrait refusé du dernier admin ne touche pas à son compte."""
        users_crud = UserCRUD()
        org_id = preparer_donnees["org_id"]
        admin_id = preparer_donnees["admin_id"]
        organisme_service._lier_admin_existant(org_id, admin_id)

        with pytest.raises(ValueError, match="Impossible de retirer le dernier administrateur"):
            organisme_service.retirer_admin_de_organisme(org_id, admin_id)

        assert str(users_crud.obtenir_utilisateur(admin_id)["organism_id"]) == str(org_id)
