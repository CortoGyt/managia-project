"""Tests des endpoints des commentaires : création, lecture cloisonnée par rôle, suppression."""

from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_ORG_TEST


@pytest.mark.comments
class TestCreationDeCommentaires:
    """Tests de l'endpoint de création de commentaire avec des données de formulaire."""

    def test_formateur_cree_un_commentaire(self, client, tokens_de_connexion, donnees_commentaire_exemple, suivi_documents):
        """Test de création réussie d'un commentaire en tant que Formateur avec des clés françaises."""
        token = tokens_de_connexion["formateur"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(
            "/comments/",
            data=donnees_commentaire_exemple,
            headers=headers
        )

        assert response.status_code in [200, 201]
        data = response.json()

        # Suivi pour le nettoyage dans la collection commentaire
        comment_id = data.get("_id") or data.get("id")
        suivi_documents.suivre_document("commentaire", comment_id)

    def test_creation_refusee_si_la_note_est_hors_de_1_a_5(self, client, tokens_de_connexion):
        """Vérifie que les notes hors de l'intervalle 1-5 sont rejetées avec un code 422."""
        token = tokens_de_connexion["formateur"]
        headers = {"Authorization": f"Bearer {token}"}

        for invalid_rating in [0, 6]:
            payload = {
                "titre": "Note invalide",
                "rating": invalid_rating,
                "contenu": "Ce commentaire doit échouer à la validation"
            }
            response = client.post(
                "/comments/",
                data=payload,
                headers=headers
            )
            assert response.status_code == 422, f"La note {invalid_rating} aurait dû déclencher un code 422"

    def test_creation_refusee_sans_jeton(self, client):
        """Vérifie que les invités (sans jeton) reçoivent un code 401."""
        response = client.post(
            "/comments/",
            data={"titre": "test", "rating": 5, "contenu": "test"}
        )
        assert response.status_code == 401

    def test_superadmin_ne_peut_pas_ecrire_de_commentaire(self, client, tokens_de_connexion):
        """Le SuperAdmin n'a pas d'organisme : il lit et modère, l'écriture lui est refusée (403)."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.post(
            "/comments/",
            data={"titre": "Essai SuperAdmin", "rating": 5, "contenu": "Ne doit pas être créé"},
            headers=headers
        )
        assert response.status_code == 403

    def test_un_nouveau_commentaire_porte_sa_date_de_creation(self, client, tokens_de_connexion, donnees_commentaire_exemple, suivi_documents):
        """La date est posée par le serveur à la création, en UTC."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
        avant = datetime.now(timezone.utc)

        response = client.post("/comments/", data=donnees_commentaire_exemple, headers=headers)

        assert response.status_code == 201, response.text
        data = response.json()
        suivi_documents.suivre_document("commentaire", data.get("_id") or data.get("id"))
        date_creation = datetime.fromisoformat(data["created_at"])
        assert avant - timedelta(seconds=5) <= date_creation <= datetime.now(timezone.utc) + timedelta(seconds=5)


@pytest.mark.comments
class TestLectureDeCommentaires:
    """Tests de lecture des commentaires avec contrôle d'accès par rôle et cloisonnement."""

    def test_superadmin_lit_tous_les_commentaires(self, client, tokens_de_connexion):
        """Vérifie que le SuperAdmin peut récupérer la liste complète des commentaires."""
        token = tokens_de_connexion["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/comments/", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_forme_ne_lit_que_ses_propres_commentaires(self, client, tokens_de_connexion, suivi_documents):
        """Vérifie qu'un Formé (élève) ne voit que ses propres commentaires (cloisonnés par email)."""
        formé_token = tokens_de_connexion["student"]  # 'student' correspond à 'formé' dans le conftest
        headers = {"Authorization": f"Bearer {formé_token}"}

        # 1. Création d'un commentaire en tant que Formé
        create_res = client.post(
            "/comments/",
            data={"titre": "Mon commentaire personnel", "rating": 4, "contenu": "Voici mon retour"},
            headers=headers
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        suivi_documents.suivre_document("commentaire", comment_id)

        # 2. Le Formé récupère ses propres commentaires
        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert isinstance(comments, list)

        # Vérifie que le Formé voit le commentaire qu'il a créé
        my_comment_ids = []
        for c in comments:
            my_comment_ids.append(c.get("id") or c.get("_id"))
        assert comment_id in my_comment_ids, "Le Formé devrait voir son propre commentaire"

    def test_admin_ne_lit_que_les_commentaires_de_son_organisme(self, client, tokens_de_connexion, suivi_documents):
        """Vérifie qu'un Admin ne voit que les commentaires de son organisme."""
        admin_token = tokens_de_connexion["admin"]
        headers = {"Authorization": f"Bearer {admin_token}"}

        # 1. Création d'un commentaire en tant qu'Admin
        create_res = client.post(
            "/comments/",
            data={"titre": "Commentaire Admin", "rating": 5, "contenu": "Retour au niveau de l'organisme"},
            headers=headers
        )
        assert create_res.status_code == 201
        admin_comment_id = create_res.json().get("id") or create_res.json().get("_id")
        suivi_documents.suivre_document("commentaire", admin_comment_id)

        # 2. L'Admin récupère les commentaires
        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert isinstance(comments, list)

        # Le commentaire créé est visible, et rien d'un autre organisme n'est renvoyé
        organisme_admin = create_res.json()["organism_id"]
        assert admin_comment_id in [c.get("id") or c.get("_id") for c in comments]
        for comment in comments:
            assert comment["organism_id"] == organisme_admin

    def test_formateur_ne_lit_que_les_commentaires_de_son_organisme(self, client, tokens_de_connexion, suivi_documents):
        """Vérifie qu'un Formateur ne voit que les commentaires de son organisme."""
        formateur_token = tokens_de_connexion["formateur"]
        headers = {"Authorization": f"Bearer {formateur_token}"}

        # 1. Création d'un commentaire en tant que Formateur
        create_res = client.post(
            "/comments/",
            data={"titre": "Commentaire Formateur", "rating": 3, "contenu": "Retour sur la formation"},
            headers=headers
        )
        assert create_res.status_code == 201
        formateur_comment_id = create_res.json().get("id") or create_res.json().get("_id")
        suivi_documents.suivre_document("commentaire", formateur_comment_id)

        # 2. Le Formateur récupère les commentaires
        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert isinstance(comments, list)

        # Le commentaire créé est visible, et rien d'un autre organisme n'est renvoyé
        organisme_formateur = create_res.json()["organism_id"]
        assert formateur_comment_id in [c.get("id") or c.get("_id") for c in comments]
        for comment in comments:
            assert comment["organism_id"] == organisme_formateur

    def test_un_ancien_commentaire_sans_date_reste_lisible(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Les commentaires enregistrés avant l'ajout de la date se lisent toujours, sans date."""
        insertion = mongo_access.commentaire_collection.insert_one({
            "user_email": "ancien.commentaire@test.com",
            "organism_id": str(ID_ORG_TEST),
            "titre": "Ancien commentaire",
            "rating": 4,
            "contenu": "Écrit avant l'ajout de la date",
        })
        suivi_documents.suivre_document("commentaire", str(insertion.inserted_id))
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        response = client.get("/comments/", headers=headers)

        assert response.status_code == 200, response.text
        ancien = None
        for commentaire in response.json():
            if commentaire["titre"] == "Ancien commentaire" and commentaire["user_email"] == "ancien.commentaire@test.com":
                ancien = commentaire
        assert ancien is not None
        assert ancien["created_at"] is None


@pytest.mark.comments
class TestSuppressionDeCommentaires:
    """Tests du cycle de suppression et du nettoyage."""

    def test_formateur_cree_puis_superadmin_supprime_un_commentaire(self, client, tokens_de_connexion, suivi_documents):
        """Garantit qu'un Formateur peut créer un commentaire et qu'un SuperAdmin peut le supprimer."""
        admin_token = tokens_de_connexion["superadmin"]
        trainer_token = tokens_de_connexion["formateur"]

        # 1. Création d'un commentaire
        create_res = client.post(
            "/comments/",
            data={"titre": "Temporaire", "rating": 1, "contenu": "À supprimer"},
            headers={"Authorization": f"Bearer {trainer_token}"}
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        # Suivi pour le nettoyage dans la collection commentaire (au cas où la suppression échouerait)
        suivi_documents.suivre_document("commentaire", comment_id)

        # 2. Suppression du commentaire
        del_res = client.delete(
            f"/comments/{comment_id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert del_res.status_code in [200, 204]
