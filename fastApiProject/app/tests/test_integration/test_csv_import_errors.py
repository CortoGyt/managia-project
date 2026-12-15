"""
Erreurs renvoyées par la confirmation d'un import CSV (/users/import/confirm) : erreur par ligne
quand un formateur est introuvable, refus du lot entier (422) quand une ligne est mal formée.
"""


class TestStructureDesErreursDImportCsv:

    def test_formateur_introuvable_renvoie_une_erreur_par_ligne(self, client_authentifie):
        """Un formateur absent de la base n'interrompt pas la requête : l'erreur est renvoyée pour sa ligne."""
        data = [
            {
                "Groupe": "TestGroup",
                "Formateur_NOM": "Unknown",
                "Formateur_Prénom": "Person",
                "Formateur_mail": "missing-formateur@test.com",
                "Eleve_NOM": "Student",
                "Eleve_Prenom": "Test",
                "Eleve_Mail": "student@example.com",
                "formateur_email_error": False,
                "email_error": False,
                "type": "formateur",
            }
        ]

        response = client_authentifie.post("/users/import/confirm", json=data)

        assert response.status_code == 200, response.text
        resp_json = response.json()
        assert len(resp_json["errors"]) == 1, resp_json
        error = resp_json["errors"][0]
        assert error["field"] == "Formateur_mail"
        assert error["error_message"] == "Le formateur n'existe pas (créez-le d'abord)"
        assert error["row_context"] == "Groupe: TestGroup, Email: missing-formateur@test.com"

    def test_groupe_manquant_renvoie_422(self, client_authentifie):
        """
        Un Groupe vide est refusé par le modèle de la requête (min_length=1) : tout le lot est
        rejeté en 422. Un CSV passé par /process ne produit jamais une telle ligne.
        """
        data = [
            {
                "Groupe": "",
                "Formateur_NOM": "Test",
                "Formateur_Prénom": "Formateur",
                "Formateur_mail": "formateur@example.com",
                "Eleve_NOM": "Test",
                "Eleve_Prenom": "Student",
                "Eleve_Mail": "student@example.com",
                "formateur_email_error": False,
                "email_error": False,
                "type": "formateur",
            }
        ]

        response = client_authentifie.post("/users/import/confirm", json=data)

        assert response.status_code == 422, response.text
        resp_json = response.json()
        assert resp_json["error"] == "validation_error"
        assert resp_json["status"] == 422
        assert "Groupe" in resp_json["errors"][0]["field"], resp_json
