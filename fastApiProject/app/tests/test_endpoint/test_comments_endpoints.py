"""Tests des endpoints des commentaires : création, lecture cloisonnée par rôle, suppression."""

from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId


@pytest.mark.comments
class TestCreationDeCommentaires:
    """Tests de l'endpoint de création de commentaire avec des données de formulaire."""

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

    def test_forme_ne_lit_que_ses_propres_commentaires(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Un Formé voit son commentaire, et aucun commentaire d'une autre personne, même de son organisme."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['student']}"}  # 'student' : le Formé du conftest

        create_res = client.post(
            "/comments/",
            data={"titre": "Mon commentaire personnel", "rating": 4, "contenu": "Voici mon retour"},
            headers=headers
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        suivi_documents.suivre_document("commentaire", comment_id)
        email_forme = create_res.json()["user_email"]

        # Commentaire d'une autre personne du même organisme : ne doit pas être renvoyé au Formé
        autre = mongo_access.commentaire_collection.insert_one({
            "user_email": "autre.personne@test.com",
            "organism_id": str(ID_ORG_TEST),
            "titre": "Commentaire d'une autre personne",
            "rating": 3,
            "contenu": "Pas pour le Formé",
        })
        suivi_documents.suivre_document("commentaire", str(autre.inserted_id))

        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert comment_id in [c.get("id") or c.get("_id") for c in comments]
        for comment in comments:
            assert comment["user_email"] == email_forme

    def test_formateur_ne_lit_que_les_commentaires_de_son_organisme(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Admin et Formateur partagent la même règle (filtre sur l'organisme) : vérifiée ici avec le Formateur."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        create_res = client.post(
            "/comments/",
            data={"titre": "Commentaire Formateur", "rating": 3, "contenu": "Retour sur la formation"},
            headers=headers
        )
        assert create_res.status_code == 201
        formateur_comment_id = create_res.json().get("id") or create_res.json().get("_id")
        suivi_documents.suivre_document("commentaire", formateur_comment_id)

        # Commentaire d'un autre organisme : ne doit pas être renvoyé
        etranger = mongo_access.commentaire_collection.insert_one({
            "user_email": "autre.organisme@test.com",
            "organism_id": str(ObjectId()),
            "titre": "Commentaire d'un autre organisme",
            "rating": 2,
            "contenu": "Hors du périmètre du Formateur",
        })
        suivi_documents.suivre_document("commentaire", str(etranger.inserted_id))

        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        ids = [c.get("id") or c.get("_id") for c in comments]
        assert formateur_comment_id in ids
        assert str(etranger.inserted_id) not in ids
        organisme_formateur = create_res.json()["organism_id"]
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

    def test_seul_le_superadmin_supprime_un_commentaire(self, client, tokens_de_connexion, suivi_documents):
        """Un Formateur reçoit 403 à la suppression ; le SuperAdmin supprime, et le commentaire disparaît de la liste."""
        superadmin = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        formateur = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        create_res = client.post(
            "/comments/",
            data={"titre": "Temporaire", "rating": 1, "contenu": "À supprimer"},
            headers=formateur
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        # Suivi pour le nettoyage dans la collection commentaire (au cas où la suppression échouerait)
        suivi_documents.suivre_document("commentaire", comment_id)

        assert client.delete(f"/comments/{comment_id}", headers=formateur).status_code == 403

        del_res = client.delete(f"/comments/{comment_id}", headers=superadmin)
        assert del_res.status_code == 200, del_res.text

        restants = client.get("/comments/", headers=superadmin).json()
        assert comment_id not in [c.get("id") or c.get("_id") for c in restants]
