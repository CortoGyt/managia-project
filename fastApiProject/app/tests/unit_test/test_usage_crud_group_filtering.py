"""
Test de usage_crud.py, filtrage par membres de groupe dans obtenir_options_hierarchie.

Ce test valide le correctif pour : les utilisateurs Admin sélectionnant un groupe
devraient voir les utilisateurs de ce groupe via le champ group_ids. Auparavant, la
recherche utilisait l'email au lieu de l'ID utilisateur, ce qui produisait une liste
usersFiltered vide (menu déroulant grisé).

Test de non-régression pour un bug PROD : quand l'admin se connectait et sélectionnait
un groupe, le sélecteur d'utilisateur était grisé (désactivé) car usersFiltered était vide.
"""
import pytest
from app.crud.usage_crud import UsageCRUD
from bson import ObjectId


@pytest.mark.usage
class TestFiltrageParGroupeDeLaConsommation:
    """Tests d'intégration du filtrage par membres de groupe dans obtenir_options_hierarchie."""

    def test_les_options_de_hierarchie_de_l_admin_renseignent_les_groupes(self, mongo_access_session, suivi_documents):
        """
        L'Admin appelle obtenir_options_hierarchie : les utilisateurs renvoyés devraient
        avoir group_ids renseigné via l'ID utilisateur (pas l'email).

        NON-RÉGRESSION : avant le correctif, la recherche de group_ids utilisait
        l'email au lieu de l'ID utilisateur, ce qui produisait une liste group_ids
        vide et un sélecteur d'utilisateur grisé côté front.
        """
        crud = UsageCRUD()  # Utilise le singleton MongoAccess

        # Préparation : création de l'organisme, de l'admin, des utilisateurs réguliers et du groupe avec ses membres
        org_id = ObjectId()
        group_id = ObjectId()
        admin_id = ObjectId()
        user1_id = ObjectId()
        user2_id = ObjectId()

        org = {"_id": org_id, "nom": "Test Org", "org_code": "TESTORG"}
        mongo_access_session.organismes_collection.insert_one(org)
        suivi_documents.suivre_document("organismes", org_id)

        # Création de l'utilisateur admin
        admin = {
            "_id": admin_id,
            "email": "admin@testorg.com",
            "nom": "Admin",
            "prenom": "Test",
            "roles": ["Admin"],
            "organism_id": org_id,
            "matricule": "TEST-XX-001"
        }
        mongo_access_session.utilisateurs_collection.insert_one(admin)
        suivi_documents.suivre_document("utilisateurs", admin_id)

        # Création des utilisateurs réguliers du même organisme
        user1 = {
            "_id": user1_id,
            "email": "user1@testorg.com",
            "nom": "User1",
            "prenom": "Test",
            "roles": ["Formé"],
            "organism_id": org_id,
            "matricule": "TEST-XX-002"
        }
        user2 = {
            "_id": user2_id,
            "email": "user2@testorg.com",
            "nom": "User2",
            "prenom": "Test",
            "roles": ["Formé"],
            "organism_id": org_id,
            "matricule": "TEST-XX-003"
        }
        mongo_access_session.utilisateurs_collection.insert_many([user1, user2])
        suivi_documents.suivre_document("utilisateurs", user1_id)
        suivi_documents.suivre_document("utilisateurs", user2_id)

        # Création du groupe avec ces utilisateurs comme membres (stockés par ID, pas par email)
        group = {
            "_id": group_id,
            "name": "Test Group",
            "organism_id": org_id,
            "membres": [str(user1_id), str(user2_id)]  # CRITIQUE : stockés en ID
        }
        mongo_access_session.groupe_collection.insert_one(group)
        suivi_documents.suivre_document("groupe", group_id)

        # L'Admin appelle obtenir_options_hierarchie
        result = crud.obtenir_options_hierarchie(
            current_user_email="admin@testorg.com",
            current_user_roles=["Admin"],
            current_user_organism_id=str(org_id)
        )

        # Vérifie la structure du résultat
        assert "available_filters" in result
        filters = result["available_filters"]

        # Recherche des entrées utilisateur
        user_entries = []
        for f in filters:
            if f.get("type") == "user":
                user_entries.append(f)
        assert len(user_entries) >= 2, f"Au moins 2 utilisateurs attendus, {len(user_entries)} obtenus"

        # Vérifie que les deux utilisateurs ont group_ids renseigné (LE CORRECTIF)
        user1_entry = None
        for u in user_entries:
            if u["id"] == "user1@testorg.com":
                user1_entry = u
                break
        user2_entry = None
        for u in user_entries:
            if u["id"] == "user2@testorg.com":
                user2_entry = u
                break

        assert user1_entry is not None, "user1 absent des filtres"
        assert user2_entry is not None, "user2 absent des filtres"

        # ASSERTION CRITIQUE : group_ids doit être renseigné
        # Si ça échoue, le bug n'est pas corrigé (recherche par email au lieu de l'ID)
        assert "group_ids" in user1_entry, "champ group_ids manquant pour user1"
        assert len(user1_entry["group_ids"]) > 0, \
            "group_ids de user1 vide : la recherche a échoué (bug : utilisation de l'email au lieu de l'ID)"
        assert str(group_id) in user1_entry["group_ids"], \
            f"le groupe {group_id} n'est pas dans les group_ids de user1"

        assert "group_ids" in user2_entry, "champ group_ids manquant pour user2"
        assert len(user2_entry["group_ids"]) > 0, \
            "group_ids de user2 vide : la recherche a échoué (bug : utilisation de l'email au lieu de l'ID)"
        assert str(group_id) in user2_entry["group_ids"], \
            f"le groupe {group_id} n'est pas dans les group_ids de user2"

    def test_les_options_de_hierarchie_du_superadmin_renseignent_les_groupes(self, mongo_access_session, suivi_documents):
        """
        Le SuperAdmin appelle obtenir_options_hierarchie : même validation que pour l'Admin,
        sur tous les organismes/groupes confondus.
        """
        crud = UsageCRUD()  # Utilise le singleton MongoAccess

        org_id = ObjectId()
        group_id = ObjectId()
        user_id = ObjectId()

        org = {"_id": org_id, "nom": "Org", "org_code": "TESTORG"}
        mongo_access_session.organismes_collection.insert_one(org)
        suivi_documents.suivre_document("organismes", org_id)

        user = {
            "_id": user_id,
            "email": "user@org.com",
            "nom": "User",
            "prenom": "Test",
            "roles": ["Formé"],
            "organism_id": org_id,
            "matricule": "TEST-XX-001"
        }
        mongo_access_session.utilisateurs_collection.insert_one(user)
        suivi_documents.suivre_document("utilisateurs", user_id)

        group = {
            "_id": group_id,
            "name": "Group",
            "organism_id": org_id,
            "membres": [str(user_id)]
        }
        mongo_access_session.groupe_collection.insert_one(group)
        suivi_documents.suivre_document("groupe", group_id)

        result = crud.obtenir_options_hierarchie(
            current_user_email="superadmin@site.com",
            current_user_roles=["SuperAdmin"],
            current_user_organism_id=None
        )

        user_entries = []
        for f in result["available_filters"]:
            if f.get("type") == "user":
                user_entries.append(f)
        user_entry = None
        for u in user_entries:
            if u["id"] == "user@org.com":
                user_entry = u
                break

        assert user_entry is not None, "user absent des filtres"
        assert "group_ids" in user_entry
        assert len(user_entry["group_ids"]) > 0, "SuperAdmin : group_ids de l'utilisateur vide"
        assert str(group_id) in user_entry["group_ids"]
