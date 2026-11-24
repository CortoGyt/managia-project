"""
Tests RBAC de contrôle d'accès aux images
==========================================

Tests de l'application du cloisonnement par propriétaire/organisme sur l'endpoint
DELETE /images/delete-image/{image_id} via verifier_acces_ressource() :
- Le SuperAdmin contourne le contrôle d'accès (supprime n'importe quelle image)
- Le propriétaire supprime sa propre image (200)
- L'Admin supprime une image d'un utilisateur du même organisme (200)
- L'Admin supprime une image d'un utilisateur d'un organisme différent (403)
- Le Formateur/Formé (ni propriétaire, ni Admin) supprime l'image d'un autre utilisateur (403)

Schéma : reprend la structure de test_videos_controle_acces.py et
         test_prompts_controle_acces.py avec une configuration multi-organismes,
         mais teste l'endpoint DELETE via verifier_acces_ressource() dans ImageService.
"""

import sys
from datetime import datetime, timezone

import pytest
from app.core.security import hacher_mot_de_passe
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId


@pytest.fixture
def preparer_images_multi_organismes(mongo_access, suivi_documents):
    """
    Crée des données de test multi-organismes pour vérifier le contrôle d'accès aux images.

    Structure :
    - ORG_A (ID_ORG_TEST) :
      - admin_a : Admin dans ORG_A
      - formateur_a : Formateur dans ORG_A
      - formé_a : Formé dans ORG_A
      - Images : 3 images appartenant à différents utilisateurs d'ORG_A

    - ORG_B (nouvel organisme) :
      - admin_b : Admin dans ORG_B
      - formateur_b : Formateur dans ORG_B
      - formé_b : Formé dans ORG_B
      - Images : 2 images appartenant à différents utilisateurs d'ORG_B

    - SuperAdmin : sans organisme (organism_id=None)

    Ce test vérifie que :
    - Admin_A ne peut pas supprimer d'images d'ORG_B
    - Admin_A peut supprimer des images d'autres utilisateurs d'ORG_A
    - Le SuperAdmin peut supprimer toutes les images des deux organismes
    - Formateur_A ne peut pas supprimer d'images d'autres utilisateurs
    - Le propriétaire peut toujours supprimer sa propre image
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "images": [],
    }

    try:
        # 1. Création du second organisme (ORG_B)
        org_b_id = ObjectId()
        mongo.organismes_collection.insert_one({
            "_id": org_b_id,
            "nom": "Test Organization B",
            "adresse": "2 Test Street B",
            "ville": "Test City B",
            "code_postal": "00001",
            "contact": "testb@test.org",
            "org_code": "TESTORG_B",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("organismes", org_b_id)
        created_docs["orgs"].append(org_b_id)

        # 2. Création des utilisateurs pour ORG_A
        admin_a_id = ObjectId()
        admin_a_email = "test.admin.a.image@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": admin_a_id,
            "email": admin_a_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "AdminA",
            "roles": ["Admin"],
            "organism_id": ID_ORG_TEST,
            "matricule": "IMAGE-ADMIN-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", admin_a_id)
        created_docs["users"].append({"email": admin_a_email, "id": admin_a_id})

        formateur_a_id = ObjectId()
        formateur_a_email = "test.formateur.a.image@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": formateur_a_id,
            "email": formateur_a_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FmtA",
            "roles": ["Formateur"],
            "organism_id": ID_ORG_TEST,
            "matricule": "IMAGE-FORM-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", formateur_a_id)
        created_docs["users"].append({"email": formateur_a_email, "id": formateur_a_id})

        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a.image@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": forme_a_id,
            "email": forme_a_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FormeA",
            "roles": ["Formé"],
            "organism_id": ID_ORG_TEST,
            "matricule": "IMAGE-STUD-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # 3. Création des utilisateurs pour ORG_B
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b.image@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": admin_b_id,
            "email": admin_b_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "AdminB",
            "roles": ["Admin"],
            "organism_id": org_b_id,
            "matricule": "IMAGE-ADMIN-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        formateur_b_id = ObjectId()
        formateur_b_email = "test.formateur.b.image@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": formateur_b_id,
            "email": formateur_b_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FmtB",
            "roles": ["Formateur"],
            "organism_id": org_b_id,
            "matricule": "IMAGE-FORM-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", formateur_b_id)
        created_docs["users"].append({"email": formateur_b_email, "id": formateur_b_id})

        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b.image@test.org"
        mongo.utilisateurs_collection.insert_one({
            "_id": forme_b_id,
            "email": forme_b_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FormeB",
            "roles": ["Formé"],
            "organism_id": org_b_id,
            "matricule": "IMAGE-STUD-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        suivi_documents.suivre_document("utilisateurs", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 4. Création des images pour ORG_A (3 images de 3 utilisateurs différents)
        image_a1 = {
            "_id": ObjectId(),
            "prompt": "A futuristic cityscape",
            "image_url": "https://example.com/image_a1.png",
            "user_email": admin_a_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }
        image_a2 = {
            "_id": ObjectId(),
            "prompt": "A serene mountain landscape",
            "image_url": "https://example.com/image_a2.png",
            "user_email": formateur_a_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }
        image_a3 = {
            "_id": ObjectId(),
            "prompt": "An abstract art piece",
            "image_url": "https://example.com/image_a3.png",
            "user_email": forme_a_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.image_collection.insert_many([image_a1, image_a2, image_a3])
        suivi_documents.suivre_document("image", image_a1["_id"])
        suivi_documents.suivre_document("image", image_a2["_id"])
        suivi_documents.suivre_document("image", image_a3["_id"])
        created_docs["images"].extend([image_a1, image_a2, image_a3])

        # 5. Création des images pour ORG_B (2 images de 2 utilisateurs différents)
        image_b1 = {
            "_id": ObjectId(),
            "prompt": "A tropical beach sunset",
            "image_url": "https://example.com/image_b1.png",
            "user_email": admin_b_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }
        image_b2 = {
            "_id": ObjectId(),
            "prompt": "A magical forest",
            "image_url": "https://example.com/image_b2.png",
            "user_email": formateur_b_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.image_collection.insert_many([image_b1, image_b2])
        suivi_documents.suivre_document("image", image_b1["_id"])
        suivi_documents.suivre_document("image", image_b2["_id"])
        created_docs["images"].extend([image_b1, image_b2])

        yield {
            "orgs": {
                "org_a": str(ID_ORG_TEST),
                "org_b": str(org_b_id),
            },
            "users": {
                "admin_a": {"id": str(admin_a_id), "email": admin_a_email},
                "formateur_a": {"id": str(formateur_a_id), "email": formateur_a_email},
                "forme_a": {"id": str(forme_a_id), "email": forme_a_email},
                "admin_b": {"id": str(admin_b_id), "email": admin_b_email},
                "formateur_b": {"id": str(formateur_b_id), "email": formateur_b_email},
                "forme_b": {"id": str(forme_b_id), "email": forme_b_email},
            },
            "images": {
                "a1": {"id": str(image_a1["_id"]), "owner": admin_a_email},
                "a2": {"id": str(image_a2["_id"]), "owner": formateur_a_email},
                "a3": {"id": str(image_a3["_id"]), "owner": forme_a_email},
                "b1": {"id": str(image_b1["_id"]), "owner": admin_b_email},
                "b2": {"id": str(image_b2["_id"]), "owner": formateur_b_email},
            }
        }

    except Exception as e:
        print(f"Erreur dans preparer_images_multi_organismes : {e}", file=sys.stderr)
        raise


@pytest.mark.images
class TestControleDAccesALaSuppressionDImages:
    """
    Tests complets du contrôle d'accès aux images via verifier_acces_ressource() sur DELETE.
    Vérifie le comportement SuperAdmin/Admin/Formateur/Formé sur DELETE /images/delete-image/{image_id}.
    """

    def test_le_proprietaire_supprime_son_image_200(
        self, client, tokens_de_connexion, preparer_images_multi_organismes, mongo_access, suivi_documents
    ):
        """
        SCÉNARIO 1 : le propriétaire supprime sa propre image → 200 OK.

        Attendu : Admin_A appelle DELETE /images/delete-image/{image_a1_id} (sa propre image)
                  Doit renvoyer 200 et l'image doit être supprimée de la base
        """
        admin_a_email = preparer_images_multi_organismes["users"]["admin_a"]["email"]
        image_a1_id = preparer_images_multi_organismes["images"]["a1"]["id"]

        # Connexion en tant qu'admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A appelle DELETE /images/delete-image/{image_a1_id} (sa propre image)
        response = client.delete(f"/images/delete-image/{image_a1_id}", headers=headers)
        assert response.status_code == 200, (
            f"DELETE /images/delete-image/{image_a1_id} a échoué : {response.text}"
        )

        result = response.json()
        assert result.get("deleted_count") == 1, (
            f"deleted_count=1 attendu, obtenu {result.get('deleted_count')} : {result}"
        )

        # Vérifie que l'image a disparu de la base
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_a1_id)})
        assert image is None, f"L'image devrait être supprimée mais existe toujours en base : {image}"

        print(f"[OK] Le propriétaire (Admin_A) supprime sa propre image {image_a1_id} → 200")

    def test_l_admin_supprime_l_image_de_son_organisme_200(
        self, client, tokens_de_connexion, preparer_images_multi_organismes, mongo_access, suivi_documents
    ):
        """
        SCÉNARIO 2 : l'Admin supprime l'image d'un utilisateur du MÊME organisme → 200 OK.

        Attendu : Admin_A appelle DELETE /images/delete-image/{image_a2_id} (appartenant à Formateur_A, même organisme)
                  Doit renvoyer 200 et l'image doit être supprimée de la base
        """
        admin_a_email = preparer_images_multi_organismes["users"]["admin_a"]["email"]
        image_a2_id = preparer_images_multi_organismes["images"]["a2"]["id"]

        # Connexion en tant qu'admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A appelle DELETE /images/delete-image/{image_a2_id} (appartenant à Formateur_A, même organisme)
        response = client.delete(f"/images/delete-image/{image_a2_id}", headers=headers)
        assert response.status_code == 200, (
            f"L'Admin devrait pouvoir supprimer une image du même organisme, obtenu {response.status_code} : {response.text}"
        )

        result = response.json()
        assert result.get("deleted_count") == 1, (
            f"deleted_count=1 attendu, obtenu {result.get('deleted_count')} : {result}"
        )

        # Vérifie que l'image a disparu de la base
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_a2_id)})
        assert image is None, f"L'image devrait être supprimée mais existe toujours en base : {image}"

        print("[OK] L'Admin (Admin_A) supprime l'image d'un utilisateur du même organisme (Formateur_A) → 200")

    def test_l_admin_ne_supprime_pas_l_image_d_un_autre_organisme_403(
        self, client, tokens_de_connexion, preparer_images_multi_organismes, mongo_access, suivi_documents
    ):
        """
        SCÉNARIO 3 : l'Admin supprime l'image d'un utilisateur d'un organisme DIFFÉRENT → 403 Forbidden.

        Attendu : Admin_A appelle DELETE /images/delete-image/{image_b1_id} (appartenant à Admin_B, organisme différent)
                  Doit renvoyer 403 Forbidden
        """
        admin_a_email = preparer_images_multi_organismes["users"]["admin_a"]["email"]
        image_b1_id = preparer_images_multi_organismes["images"]["b1"]["id"]

        # Connexion en tant qu'admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A tente de supprimer image_b1 (d'un organisme différent)
        response = client.delete(f"/images/delete-image/{image_b1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Admin_A devrait recevoir un 403 pour une image d'un autre organisme, obtenu {response.status_code} : {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "non autorisé" in error_detail.lower(), (
            f"'non autorisé' attendu dans le message d'erreur, obtenu : {error_detail}"
        )

        # Vérifie que l'image existe toujours en base (non supprimée)
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_b1_id)})
        assert image is not None, "L'image ne devrait PAS être supprimée puisque la suppression était interdite"

        print("[OK] L'Admin (Admin_A) tente de supprimer l'image d'un utilisateur d'un autre organisme → 403")

    def test_le_formateur_ne_supprime_pas_l_image_d_un_autre_utilisateur_403(
        self, client, tokens_de_connexion, preparer_images_multi_organismes, mongo_access, suivi_documents
    ):
        """
        SCÉNARIO 4 : le Formateur/Formé (ni propriétaire, ni Admin) supprime l'image d'un autre utilisateur → 403 Forbidden.

        Attendu : Formateur_A appelle DELETE /images/delete-image/{image_a1_id} (appartenant à Admin_A, même organisme mais pas propriétaire)
                  Doit renvoyer 403 Forbidden
        """
        formateur_a_email = preparer_images_multi_organismes["users"]["formateur_a"]["email"]
        image_a1_id = preparer_images_multi_organismes["images"]["a1"]["id"]

        # Connexion en tant que formateur_a
        response = client.post(
            "/auth/token",
            data={"username": formateur_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Échec de la connexion : {response.text}"
        formateur_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {formateur_a_token}"}

        # Formateur_A tente de supprimer image_a1 (appartenant à Admin_A, même organisme mais pas propriétaire)
        response = client.delete(f"/images/delete-image/{image_a1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Le Formateur devrait recevoir un 403 pour une image dont il n'est pas propriétaire, obtenu {response.status_code} : {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "non autorisé" in error_detail.lower(), (
            f"'non autorisé' attendu dans le message d'erreur, obtenu : {error_detail}"
        )

        # Vérifie que l'image existe toujours en base (non supprimée)
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_a1_id)})
        assert image is not None, "L'image ne devrait PAS être supprimée puisque la suppression était interdite"

        print("[OK] Le Formateur (Formateur_A) tente de supprimer l'image d'un autre utilisateur → 403")

    def test_le_superadmin_supprime_n_importe_quelle_image_200(
        self, client, tokens_de_connexion, preparer_images_multi_organismes, mongo_access, suivi_documents
    ):
        """
        BONUS : le SuperAdmin contourne le contrôle d'accès et supprime n'importe quelle image → 200 OK.

        Attendu : le SuperAdmin appelle DELETE /images/delete-image/{image_b1_id} (d'un organisme différent)
                  Doit renvoyer 200 et l'image doit être supprimée de la base (contrôle d'accès contourné)
        """
        superadmin_token = tokens_de_connexion.get("superadmin")
        assert superadmin_token, "Jeton superadmin introuvable dans tokens_de_connexion"
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # Le SuperAdmin supprime image_b1 (d'org_b)
        image_b1_id = preparer_images_multi_organismes["images"]["b1"]["id"]
        response = client.delete(f"/images/delete-image/{image_b1_id}", headers=headers)
        assert response.status_code == 200, (
            f"Le SuperAdmin devrait pouvoir supprimer n'importe quelle image, obtenu {response.status_code} : {response.text}"
        )

        result = response.json()
        assert result.get("deleted_count") == 1, (
            f"deleted_count=1 attendu, obtenu {result.get('deleted_count')} : {result}"
        )

        # Vérifie que l'image a disparu de la base
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_b1_id)})
        assert image is None, f"L'image devrait être supprimée mais existe toujours en base : {image}"

        print("[OK] Le SuperAdmin supprime une image d'un organisme différent → 200 (contournement)")
