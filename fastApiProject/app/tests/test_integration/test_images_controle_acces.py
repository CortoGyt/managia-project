"""
Contrôle d'accès à la suppression d'images (DELETE /images/delete-image/{image_id}) :
le propriétaire et l'Admin de son organisme peuvent supprimer, le SuperAdmin aussi ;
un Admin d'un autre organisme ou un Formateur non propriétaire reçoivent 403.
"""

from datetime import datetime, timedelta, timezone

import pytest
from app.auth.oauth2 import creer_token_acces
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId


def _entetes(email: str) -> dict:
    jeton = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {jeton}"}


@pytest.fixture
def images(mongo_access, suivi_documents, fabrique_utilisateur_en_base, db_organisme_factory):
    """Organisme A (organisme de test) : un Admin et un Formateur, chacun avec une image.
    Organisme B : un Admin avec une image."""
    org_b = db_organisme_factory(org_code="IMAGESORGB")
    admin_a = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=ID_ORG_TEST)
    formateur_a = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=ID_ORG_TEST)
    admin_b = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org_b["_id"])

    def _image(proprietaire):
        image_id = ObjectId()
        mongo_access.image_collection.insert_one({
            "_id": image_id,
            "prompt": "Image de test",
            "image_url": "https://example.com/image.png",
            "user_email": proprietaire["email"],
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("image", image_id)
        return str(image_id)

    return {
        "admin_a": admin_a["email"],
        "formateur_a": formateur_a["email"],
        "image_admin_a": _image(admin_a),
        "image_formateur_a": _image(formateur_a),
        "image_admin_b": _image(admin_b),
    }


def _image_en_base(mongo_access, image_id):
    return mongo_access.image_collection.find_one({"_id": ObjectId(image_id)})


@pytest.mark.images
class TestControleDAccesALaSuppressionDImages:

    def test_le_proprietaire_supprime_son_image_200(self, client, images, mongo_access):
        response = client.delete(
            f"/images/delete-image/{images['image_admin_a']}", headers=_entetes(images["admin_a"])
        )

        assert response.status_code == 200, response.text
        assert response.json()["deleted_count"] == 1
        assert _image_en_base(mongo_access, images["image_admin_a"]) is None

    def test_l_admin_supprime_l_image_de_son_organisme_200(self, client, images, mongo_access):
        """L'Admin supprime l'image d'un Formateur de son organisme."""
        response = client.delete(
            f"/images/delete-image/{images['image_formateur_a']}", headers=_entetes(images["admin_a"])
        )

        assert response.status_code == 200, response.text
        assert response.json()["deleted_count"] == 1
        assert _image_en_base(mongo_access, images["image_formateur_a"]) is None

    def test_l_admin_ne_supprime_pas_l_image_d_un_autre_organisme_403(self, client, images, mongo_access):
        response = client.delete(
            f"/images/delete-image/{images['image_admin_b']}", headers=_entetes(images["admin_a"])
        )

        assert response.status_code == 403, response.text
        assert "non autorisé" in response.json()["detail"].lower()
        assert _image_en_base(mongo_access, images["image_admin_b"]) is not None

    def test_le_formateur_ne_supprime_pas_l_image_d_un_autre_utilisateur_403(self, client, images, mongo_access):
        """Même organisme, mais le Formateur n'est ni propriétaire ni Admin."""
        response = client.delete(
            f"/images/delete-image/{images['image_admin_a']}", headers=_entetes(images["formateur_a"])
        )

        assert response.status_code == 403, response.text
        assert "non autorisé" in response.json()["detail"].lower()
        assert _image_en_base(mongo_access, images["image_admin_a"]) is not None

    def test_le_superadmin_supprime_n_importe_quelle_image_200(
        self, client, images, mongo_access, tokens_de_connexion
    ):
        """Le SuperAdmin supprime l'image d'un autre organisme."""
        entetes = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        response = client.delete(f"/images/delete-image/{images['image_admin_b']}", headers=entetes)

        assert response.status_code == 200, response.text
        assert response.json()["deleted_count"] == 1
        assert _image_en_base(mongo_access, images["image_admin_b"]) is None
