"""
Tests d'intégration pour les messages d'erreur de validation du mot de passe
dans les endpoints d'authentification.
Teste que les messages d'erreur appropriés sont renvoyés quand le mot de passe
ne respecte pas les exigences.
"""



class TestErreursDeValidationDuMotDePasse:
    """Teste que les messages d'erreur de validation du mot de passe sont correctement renvoyés."""

    def test_finalisation_refusee_sans_majuscule_dans_le_mot_de_passe(self, client):
        """
        Vérifie que finalize-signup renvoie une erreur de validation quand le mot de passe n'a pas de majuscule.
        """
        # Mot de passe : test123 (majuscule manquante)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "test123"  # pragma: allowlist secret
            }
        )

        # Devrait échouer avec 422 (erreur de validation) ou 400 (requête invalide)
        assert response.status_code in [400, 422], f"Attendu 400 ou 422, obtenu {response.status_code}"
        data = response.json()
        assert "detail" in data
        assert "majuscule" in data["detail"].lower() or "uppercase" in data["detail"].lower(), \
            f"Le message d'erreur devrait mentionner l'exigence de majuscule : {data['detail']}"

    def test_finalisation_refusee_si_le_mot_de_passe_est_trop_court(self, client):
        """
        Vérifie que finalize-signup renvoie une erreur de validation quand le mot de passe est trop court.
        """
        # Mot de passe : Abc1 (seulement 4 caractères)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "Abc1"  # pragma: allowlist secret
            }
        )

        assert response.status_code in [400, 422]
        data = response.json()
        assert "detail" in data
        assert "6" in data["detail"], \
            f"Le message d'erreur devrait mentionner le minimum de 6 caractères : {data['detail']}"

    def test_finalisation_refusee_sans_chiffre_dans_le_mot_de_passe(self, client):
        """
        Vérifie que finalize-signup renvoie une erreur de validation quand le mot de passe n'a pas de chiffre.
        """
        # Mot de passe : AbcDefg (aucun chiffre)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "AbcDefg"  # pragma: allowlist secret
            }
        )

        assert response.status_code in [400, 422]
        data = response.json()
        assert "detail" in data
        assert "chiffre" in data["detail"].lower() or "digit" in data["detail"].lower(), \
            f"Le message d'erreur devrait mentionner l'exigence de chiffre : {data['detail']}"

    def test_mot_de_passe_valide_puis_echec_sur_un_jeton_invalide(self, client):
        """
        Vérifie qu'un mot de passe valide passe la validation mais échoue à cause d'un jeton invalide.
        Ce test vérifie que la validation du mot de passe a lieu AVANT la validation du jeton.
        """
        # Mot de passe : ValidPass123 (respecte toutes les exigences)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "invalid_token_xyz",
                "password": "ValidPass123"  # pragma: allowlist secret
            }
        )

        # Devrait échouer à cause du jeton invalide, PAS de la validation du mot de passe
        # Le message d'erreur devrait concerner le jeton, pas le mot de passe
        assert response.status_code in [400, 401]
        data = response.json()
        assert "detail" in data
        # Vérifie que l'erreur concerne le jeton/l'activation, pas les exigences du mot de passe
        error_lower = data["detail"].lower()
        assert "invalid" in error_lower or "expiré" in error_lower or "expired" in error_lower, \
            f"L'erreur devrait concerner le jeton, obtenu : {data['detail']}"

    def test_mot_de_passe_bien_forme_passe_la_validation_puis_echoue_sur_le_jeton(self, client):
        """
        Vérifie qu'un mot de passe correctement formé passe la validation.
        """
        # Mot de passe : StrongPassword123 (respecte toutes les exigences)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "StrongPassword123"  # pragma: allowlist secret
            }
        )

        # Devrait échouer à cause du jeton invalide, PAS d'une erreur de validation du mot de passe (422/validation)
        # Si ça renvoie 422, c'est une erreur de validation du mot de passe qu'on ne veut pas
        assert response.status_code != 422, \
            f"Un mot de passe fort ne devrait pas déclencher d'erreur de validation (422). Obtenu : {response.status_code}, {response.json()}"

        # Devrait plutôt être 400 (requête invalide) à cause du jeton invalide
        data = response.json()
        assert "detail" in data
        error_lower = data["detail"].lower()
        assert "invalid" in error_lower or "expiré" in error_lower or "expired" in error_lower or "token" in error_lower, \
            f"L'erreur devrait concerner la validation du jeton, pas le mot de passe : {data['detail']}"
