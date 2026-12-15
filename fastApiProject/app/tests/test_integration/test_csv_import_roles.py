"""
Test d'intégration : l'aperçu de l'import CSV (POST /users/import/process) est refusé
aux Formés et aux Formateurs, comme la confirmation.
"""

from io import BytesIO

import pytest

CSV_VALIDE = (
    b"Organisme,Groupe,Formateur_NOM,Formateur_Pr\xc3\xa9nom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
    b"Test Org,Groupe A,Dupont,Jean,formateur.inconnu@test.com,Martin,Marie,marie.martin@test.com\n"
)


def _connecter(client, utilisateur):
    """Connexion par le vrai endpoint : le client garde le cookie access_token."""
    connexion = client.post(
        "/auth/token",
        data={"username": utilisateur["email"], "password": "MotDePasseTest123!"},  # pragma: allowlist secret
    )
    assert connexion.status_code == 200, connexion.text


def _apercu(client):
    return client.post("/users/import/process", files={"file": ("data.csv", BytesIO(CSV_VALIDE), "text/csv")})


class TestApercuImportCsvRoles:
    @pytest.mark.parametrize("role", ["Formé", "Formateur"])
    def test_un_role_non_autorise_recoit_403(self, client, fabrique_utilisateur_en_base, role):
        utilisateur = fabrique_utilisateur_en_base(roles=[role], password="MotDePasseTest123!")  # pragma: allowlist secret
        _connecter(client, utilisateur)

        reponse = _apercu(client)
        assert reponse.status_code == 403, reponse.text
