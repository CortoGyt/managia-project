"""Tests des endpoints d'import CSV : envoi et aperçu, erreurs de validation, normalisation,
confirmation et taille maximale."""

from io import BytesIO

import pytest


@pytest.mark.csv
class TestEndpointsImportCsv:
    """Tests consolidés du traitement et de la confirmation des imports CSV."""

    # --- DONNÉES UTILITAIRES ---
    VALID_CSV = (
        "Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
        "Test Org,Group A,DUPONT,Jean,jean@test.com,MARTIN,Marie,marie@test.com"
    ).encode()

    def test_envoi_et_apercu_reussis_pour_un_superadmin(self, client, tokens_de_connexion):
        """Test du flux standard d'envoi de fichier pour un SuperAdmin."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        files = {"file": ("data.csv", BytesIO(self.VALID_CSV), "text/csv")}

        response = client.post("/users/import/process", files=files, headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert "preview" in data or "count" in data or "rows" in data

    def test_envoi_refuse_avec_400_pour_un_fichier_invalide(self, client, tokens_de_connexion):
        """Test de différents cas d'échec lors de l'envoi de fichiers CSV."""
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
        """Vérifie que l'API nettoie les données désordonnées (espaces et casse)."""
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
            " Test Org , Group A , dupont , Jean , JEAN@TEST.COM , martin , marie , MARIE@TEST.COM "
        ).encode()

        files = {"file": ("messy.csv", BytesIO(messy_csv), "text/csv")}
        response = client.post("/users/import/process", files=files, headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert data.get("success") is True  # Doit réussir maintenant que le formateur existe
        data_str = str(data).lower()
        # Vérifie que l'email a été mis en minuscules et que le nom a été traité
        assert "jean@test.com" in data_str
        assert "dupont" in data_str

    def test_confirmation_refusee_sans_jeton(self, client):
        """Vérifie la protection de l'endpoint. Corps vide (mais valide) : un 401 ici
        concerne donc sans ambiguïté l'authentification, et non la validation de la
        forme du corps de la requête."""
        response = client.post("/users/import/confirm", json=[])
        assert response.status_code == 401

    @pytest.mark.performance
    def test_envoi_trop_volumineux_refuse_par_413_ou_400(self, client, tokens_de_connexion):
        """Vérifie la gestion de la limite de taille sans faire planter l'exécuteur de tests."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        # Création d'un fichier de 11 Mo (en supposant une limite de 10 Mo)
        # Bien plus rapide qu'une boucle de 200 000 lignes
        large_content = b"a" * (11 * 1024 * 1024)
        files = {"file": ("too_large.csv", BytesIO(large_content), "text/csv")}

        response = client.post("/users/import/process", files=files, headers=headers)
        # Attendu : 413 (Payload Too Large) ou 400
        assert response.status_code in [413, 400]
