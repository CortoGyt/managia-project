"""Rôles autorisés sur l'aperçu d'import CSV : seuls SuperAdmin et Admin peuvent envoyer un fichier."""

from io import BytesIO

import pytest

CSV_VALIDE = (
    "Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
    "Test Org,Group A,DUPONT,Jean,jean@test.com,MARTIN,Marie,marie@test.com"
).encode()

URL_APERCU = "/users/import/process"


def envoyer_fichier(client, headers=None):
    fichiers = {"file": ("data.csv", BytesIO(CSV_VALIDE), "text/csv")}
    return client.post(URL_APERCU, files=fichiers, headers=headers or {})


@pytest.mark.csv
class TestRolesApercuImportCsv:

    def test_un_formateur_ne_peut_pas_apercevoir_un_import(self, client, formateur_headers):
        reponse = envoyer_fichier(client, formateur_headers)

        assert reponse.status_code == 403, reponse.text

    def test_un_forme_ne_peut_pas_apercevoir_un_import(self, client, student_headers):
        reponse = envoyer_fichier(client, student_headers)

        assert reponse.status_code == 403, reponse.text

    def test_sans_jeton_l_apercu_est_refuse(self, client):
        reponse = envoyer_fichier(client)

        assert reponse.status_code in (401, 403), reponse.text

    def test_un_admin_peut_apercevoir_un_import(self, client, admin_headers):
        reponse = envoyer_fichier(client, admin_headers)

        assert reponse.status_code == 200, reponse.text

    def test_un_superadmin_peut_apercevoir_un_import(self, client, superadmin_headers):
        reponse = envoyer_fichier(client, superadmin_headers)

        assert reponse.status_code == 200, reponse.text
