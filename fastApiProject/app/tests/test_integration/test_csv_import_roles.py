"""
Test d'intégration de B2 (audit du 30/10/2026) : l'aperçu de l'import CSV (POST /users/import/process)
est réservé à SuperAdmin et Admin, comme la confirmation.

Avant le correctif, tout utilisateur connecté pouvait téléverser un CSV et lire le rapport
formateurs_validation, donc savoir quels e-mails de formateurs existent dans son organisme.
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
    def test_un_role_non_autorise_recoit_403(self, client, db_user_factory, role):
        utilisateur = db_user_factory(roles=[role], password="MotDePasseTest123!")  # pragma: allowlist secret
        _connecter(client, utilisateur)

        reponse = _apercu(client)
        assert reponse.status_code == 403, reponse.text

    def test_un_admin_obtient_l_apercu(self, authenticated_client):
        reponse = _apercu(authenticated_client)
        assert reponse.status_code == 200, reponse.text

    def test_sans_connexion_repond_401(self, client):
        reponse = _apercu(client)
        assert reponse.status_code == 401, reponse.text
