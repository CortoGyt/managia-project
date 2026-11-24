"""
Tests d'intégration pour l'affichage des noms d'administrateur dans l'endpoint des admins d'organisme.
Vérifie que les champs prenom et nom sont correctement renvoyés et affichés.
"""

import uuid

from app.core.security import hacher_mot_de_passe
from app.crud.users_crud import UserCRUD
from app.models.users_model import UserCreate
from app.services.organisme_service import organisme_service
from bson import ObjectId


class TestAffichageDesNomsDAdmins:
    """Teste que les noms d'administrateur sont correctement affichés par l'endpoint."""

    def test_les_admins_d_un_organisme_ont_les_champs_prenom_et_nom(self, client, suivi_documents, headers_superadmin):
        """
        Vérifie que GET /organismes/{org_id}/admins renvoie des objets admin avec les champs prenom et nom.
        """
        users_crud = UserCRUD()

        # Création de l'utilisateur admin pour l'organisme avec prenom/nom (désormais requis)
        unique_email = f"admin.no.names.{uuid.uuid4().hex[:8]}@test.com"
        utilisateur_admin = UserCreate(
            email=unique_email,
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),
            is_active=True,
            nom="TestNom",
            prenom="TestPrenom",
        )
        created_admin = users_crud.creer_utilisateur(utilisateur_admin)
        admin_id = str(created_admin["_id"])
        suivi_documents.suivre_document("utilisateurs", ObjectId(admin_id))

        # Création de l'organisme de test
        unique_org_name = f"Test Org for Admin Names {uuid.uuid4().hex[:8]}"
        org_data = {
            "nom": unique_org_name,
            "adresse": "123 Test St",
            "ville": "TestCity",
            "code_postal": "12345",
            "contact": "test@test.com",
            "org_code": "TESTORG"
        }
        created_org = organisme_service.creer_organisme(org_data)
        org_id = str(created_org["_id"])
        suivi_documents.suivre_document("organismes", created_org["_id"])

        # Liaison de l'admin à l'organisme
        organisme_service._lier_admin_existant(org_id, admin_id)

        # Appel de l'endpoint des admins de l'organisme avec authentification
        response = client.get(f"/organismes/{org_id}/admins", headers=headers_superadmin)

        assert response.status_code == 200
        admins = response.json()

        assert len(admins) > 0
        first_admin = admins[0]

        # Vérifie que tous les champs attendus sont présents
        assert "id" in first_admin or "_id" in first_admin
        assert "email" in first_admin
        assert "prenom" in first_admin
        assert "nom" in first_admin
        assert "is_active" in first_admin
        assert "is_primary" in first_admin

        print(f"Réponse admin : {first_admin}")

    def test_les_noms_renseignes_des_admins_sont_renvoyes(self, client, suivi_documents, headers_superadmin):
        """
        Teste que lorsque les admins ont des valeurs prenom/nom, elles sont correctement renvoyées.
        """
        users_crud = UserCRUD()

        # Création de l'utilisateur admin AVEC prenom et nom
        unique_email = f"admin_with_name.{uuid.uuid4().hex[:8]}@test.com"
        utilisateur_admin = UserCreate(
            email=unique_email,
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hacher_mot_de_passe("TestTest123"),
            is_active=True,
            prenom="Jean",
            nom="Dupont"
        )
        created_admin = users_crud.creer_utilisateur(utilisateur_admin)
        admin_id = str(created_admin["_id"])
        suivi_documents.suivre_document("utilisateurs", ObjectId(admin_id))

        # Création de l'organisme de test
        unique_org_name = f"Test Org for Admin With Names {uuid.uuid4().hex[:8]}"
        org_data = {
            "nom": unique_org_name,
            "adresse": "456 Test Ave",
            "ville": "TestCity2",
            "code_postal": "54321",
            "contact": "test2@test.com",
            "org_code": "TESTORG"
        }
        created_org = organisme_service.creer_organisme(org_data)
        org_id = str(created_org["_id"])
        suivi_documents.suivre_document("organismes", created_org["_id"])

        # Liaison de l'admin à l'organisme
        organisme_service._lier_admin_existant(org_id, admin_id)

        # Appel de l'endpoint des admins de l'organisme avec authentification
        response = client.get(f"/organismes/{org_id}/admins", headers=headers_superadmin)

        assert response.status_code == 200
        admins = response.json()

        assert len(admins) > 0
        first_admin = admins[0]

        # Vérifie que prenom et nom sont bien renseignés
        assert first_admin.get("prenom") == "Jean"
        assert first_admin.get("nom") == "Dupont"
        assert first_admin.get("email") == unique_email
        print(f"Admin avec noms : {first_admin}")
