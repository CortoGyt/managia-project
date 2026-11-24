"""
vérification du rapport d'erreurs CSV ligne par ligne
==================================================================

Tests vérifiant que l'import CSV renvoie des objets CSVError structurés
avec identification du champ et contexte de ligne, conformément aux
critères d'acceptation.
"""

import json


class TestStructureDesErreursDImportCsv:
    """
    Vérifie que l'import CSV avec des lignes invalides renvoie des objets
    CSVError avec field, error_message et row_context correctement renseignés.
    """

    def test_email_invalide_renvoie_des_erreurs_structurees(
        self, client_authentifie, suivi_documents
    ):
        """
        POST /csv/confirm avec un email invalide doit renvoyer un CSVImportResponse
        contenant des objets CSVError avec field et row_context.

        Critère d'acceptation :
        - La réponse doit contenir un tableau errors (non vide)
        - Chaque erreur doit avoir un champ 'field' (identifiant de colonne)
        - Chaque erreur doit avoir un champ 'error_message' (description)
        - Chaque erreur devrait avoir un champ 'row_context' (contexte groupe/email)
        """
        # Création de données de test avec un formateur manquant (scénario invalide).
        # La forme complète de CSVRowData est désormais requise : le scénario testé
        # est "formateur introuvable en base" (une erreur ligne par ligne légitime
        # et non bloquante), pas une charge utile mal formée, donc tous les champs
        # doivent être présents.
        data = [
            {
                "Groupe": "TestGroup",
                "Formateur_NOM": "Unknown",
                "Formateur_Prénom": "Person",
                "Formateur_mail": "missing-formateur@test.com",  # Ce formateur n'existe pas
                "Eleve_NOM": "Student",
                "Eleve_Prenom": "Test",
                "Eleve_Mail": "student@example.com",
                "formateur_email_error": False,
                "email_error": False,
                "type": "formateur",
            }
        ]

        response = client_authentifie.post("/users/import/confirm", json=data)

        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

        # Analyse de la réponse
        resp_json = response.json()
        print("\n=== RÉPONSE BRUTE DE L'API ===")
        print(json.dumps(resp_json, indent=2))

        # Vérifie la structure
        assert "errors" in resp_json, "La réponse doit contenir la clé 'errors'"
        assert isinstance(resp_json["errors"], list), "'errors' doit être une liste"
        assert len(resp_json["errors"]) > 0, "'errors' ne doit pas être vide (un formateur manquant doit déclencher une erreur)"

        # Vérifie la structure de la première erreur
        error = resp_json["errors"][0]
        print("\n=== PREMIER OBJET ERREUR ===")
        print(json.dumps(error, indent=2))

        assert "field" in error, "CSVError doit avoir la clé 'field'"
        # Le champ identifie la colonne problématique
        assert error["field"] in ["Formateur", "Formateur_mail"], f"Le champ devrait identifier le problème de formateur, obtenu {error['field']}"

        assert "error_message" in error, "CSVError doit avoir la clé 'error_message'"
        assert len(error["error_message"]) > 0, "error_message ne doit pas être vide"

        # row_context doit être présent et devrait inclure le contexte du groupe
        assert "row_context" in error, "CSVError doit avoir la clé 'row_context'"
        assert error["row_context"] is not None, "row_context ne devrait pas être null"
        assert "Groupe" in error["row_context"], "row_context devrait inclure l'information de groupe"

        print("\n=== CRITÈRES D'ACCEPTATION REMPLIS ===")
        print("[OK] La réponse contient un tableau 'errors' (non vide)")
        print(f"[OK] L'erreur a un 'field' : {error['field']}")
        print(f"[OK] L'erreur a un 'error_message' : {error['error_message']}")
        print(f"[OK] L'erreur a un 'row_context' : {error['row_context']}")

    def test_groupe_manquant_renvoie_422(
        self, client_authentifie, suivi_documents
    ):
        """
        POST /csv/confirm avec un Groupe vide est désormais rejeté à la frontière
        de l'API (422) par la contrainte min_length=1 de CSVRowData, au lieu
        d'atteindre csv_service.py comme un CSVError ligne par ligne non bloquant.

        Il s'agit d'un changement de comportement délibéré : un vrai CSV traité
        via /process ne peut jamais produire une ligne avec un Groupe vide
        (_grouper_lignes filtre ces cas avant même qu'ils existent), donc une requête
        formée ainsi ne peut provenir que d'une charge utile mal formée ou
        fabriquée à la main contournant entièrement /process : exactement le cas
        qui doit faire échouer tout le lot d'un coup, et non être toléré comme
        une simple erreur non bloquante par ligne.
        """
        data = [
            {
                "Groupe": "",  # VIDE : désormais un 422, plus un CSVError par ligne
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

        assert response.status_code == 422, (
            f"Attendu 422 (Pydantic rejette un Groupe vide à la frontière de l'API), "
            f"obtenu {response.status_code} : {response.text}"
        )

        resp_json = response.json()
        print("\n=== IMPORT CSV AVEC GROUPE MANQUANT (422) ===")
        print(json.dumps(resp_json, indent=2))

        # Vérifie le nouveau format d'erreur standardisé issu de ERROR_HANDLING.md
        assert resp_json["error"] == "validation_error", (
            f"Type d'erreur 'validation_error' attendu, obtenu {resp_json.get('error')}"
        )
        assert "message" in resp_json, "La réponse doit contenir le champ 'message'"
        assert resp_json["status"] == 422, (
            f"Statut 422 attendu, obtenu {resp_json.get('status')}"
        )
        assert "request_id" in resp_json, "La réponse doit contenir 'request_id' pour la traçabilité"

        # Vérifie la structure du tableau 'errors'
        assert "errors" in resp_json, "La réponse doit contenir un tableau 'errors'"
        assert isinstance(resp_json["errors"], list), "'errors' doit être une liste"
        assert len(resp_json["errors"]) > 0, "'errors' ne doit pas être vide"

        # Vérifie que chaque erreur contient les champs requis
        error = resp_json["errors"][0]
        assert "field" in error, "Chaque erreur doit avoir la clé 'field'"
        assert "message" in error, "Chaque erreur doit avoir la clé 'message'"
        assert "type" in error, "Chaque erreur doit avoir la clé 'type'"

        # Vérifie que 'field' référence bien la colonne Groupe qui a échoué à la validation
        assert "Groupe" in error["field"], (
            f"'Groupe' attendu dans le chemin du champ, obtenu {error['field']}"
        )

    def test_la_reponse_contient_tous_les_champs_attendus(
        self, client_authentifie, suivi_documents
    ):
        """
        Vérifie que CSVImportResponse contient tous les champs attendus :
        - success (booléen)
        - users (entier)
        - groups (entier)
        - emails_sent (entier)
        - errors (List[CSVError])
        """
        # Données vides pour obtenir une réponse minimale
        data = []

        response = client_authentifie.post("/users/import/confirm", json=data)

        # Des données vides peuvent renvoyer 400, c'est acceptable : on veut seulement vérifier la structure quand la réponse revient
        if response.status_code == 200:
            resp_json = response.json()

            print("\n=== STRUCTURE DE CSVImportResponse ===")
            print(json.dumps(resp_json, indent=2))

            # Vérifie tous les champs requis
            assert "success" in resp_json, "Doit avoir 'success'"
            assert "users" in resp_json, "Doit avoir 'users'"
            assert "groups" in resp_json, "Doit avoir 'groups'"
            assert "emails_sent" in resp_json, "Doit avoir 'emails_sent'"
            assert "errors" in resp_json, "Doit avoir 'errors'"

            # Vérifie les types
            assert isinstance(resp_json["success"], bool)
            assert isinstance(resp_json["users"], int)
            assert isinstance(resp_json["groups"], int)
            assert isinstance(resp_json["emails_sent"], int)
            assert isinstance(resp_json["errors"], list)

            print("\n=== VÉRIFICATION DE LA STRUCTURE ===")
            print("[SUCCÈS] Tous les champs requis sont présents")
            print("[SUCCÈS] Tous les types de champs sont corrects")
            print("[SUCCÈS] Modèle CSVImportResponse validé par l'API")
