"""Tests des endpoints d'import CSV : refus d'un fichier invalide et normalisation de l'aperçu."""

from io import BytesIO

import pytest


@pytest.mark.csv
class TestEndpointsImportCsv:
    """Tests de la route d'aperçu de l'import CSV."""

    def test_envoi_refuse_avec_400_pour_un_fichier_invalide(self, client, tokens_de_connexion):
        """Un fichier aux colonnes manquantes, puis un fichier vide, sont refusés en 400."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # 1. Colonnes manquantes
        bad_csv = b"Organisme,Groupe\nTest,A"
        files = {"file": ("bad.csv", BytesIO(bad_csv), "text/csv")}
        res = client.post("/users/import/process", files=files, headers=headers)
        assert res.status_code == 400

        # 2. Fichier vide
        files = {"file": ("empty.csv", BytesIO(b""), "text/csv")}
        res = client.post("/users/import/process", files=files, headers=headers)
        assert res.status_code == 400

    def test_les_espaces_et_la_casse_sont_normalises(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """L'aperçu renvoie des valeurs nettoyées : sans espaces autour, noms en majuscules,
        prénoms avec une majuscule initiale, e-mails en minuscules."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # Création d'un formateur pour satisfaire la validation
        formateur_email = "jean@test.com"
        mongo_access.utilisateurs_collection.delete_one({"email": formateur_email})
        result = mongo_access.utilisateurs_collection.insert_one({
            "email": formateur_email,
            "nom": "DUPONT",
            "prenom": "Jean",
            "roles": ["Formateur"],
            "is_active": True,
        })
        suivi_documents.suivre_document("utilisateurs", result.inserted_id)

        messy_csv = (
            "Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            " Test Org , Group A , dupont , jean , JEAN@TEST.COM , martin , marie , MARIE@TEST.COM "
        ).encode()

        files = {"file": ("messy.csv", BytesIO(messy_csv), "text/csv")}
        response = client.post("/users/import/process", files=files, headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        ligne_formateur = None
        ligne_eleve = None
        for ligne in data["preview"]:
            if ligne["type"] == "formateur":
                ligne_formateur = ligne
            elif ligne["type"] == "eleve":
                ligne_eleve = ligne

        assert ligne_formateur["Groupe"] == "Group A"
        assert ligne_formateur["Formateur_NOM"] == "DUPONT"
        assert ligne_formateur["Formateur_Prénom"] == "Jean"
        assert ligne_formateur["Formateur_mail"] == "jean@test.com"

        assert ligne_eleve["Groupe"] == "Group A"
        assert ligne_eleve["Eleve_NOM"] == "MARTIN"
        assert ligne_eleve["Eleve_Prenom"] == "Marie"
        assert ligne_eleve["Eleve_Mail"] == "marie@test.com"
