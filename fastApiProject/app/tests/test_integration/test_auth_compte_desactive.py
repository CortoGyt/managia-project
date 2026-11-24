"""
Test d'intégration : un compte désactivé par un administrateur
perd son accès immédiatement, même avec un jeton encore valide.

Avant le correctif, obtenir_utilisateur_courant ne lisait jamais is_active : un jeton émis avant la
désactivation restait accepté jusqu'à son expiration (24 h).
"""


class TestCompteDesactive:
    def test_jeton_refuse_apres_desactivation_puis_accepte_apres_reactivation(self, client, fabrique_utilisateur_en_base, mongo_access):
        """Même jeton : 200 compte actif, 401 compte désactivé, 200 compte réactivé."""
        utilisateur = fabrique_utilisateur_en_base(password="MotDePasseTest123!")  # pragma: allowlist secret

        # 1. Connexion par le vrai endpoint : le client garde le cookie access_token
        connexion = client.post(
            "/auth/token",
            data={"username": utilisateur["email"], "password": "MotDePasseTest123!"},  # pragma: allowlist secret
        )
        assert connexion.status_code == 200, connexion.text

        reponse = client.get("/auth/protected-route")
        assert reponse.status_code == 200, reponse.text

        # 2. Désactivation directe en base : le même jeton doit être refusé
        mongo_access.utilisateurs_collection.update_one({"_id": utilisateur["_id"]}, {"$set": {"is_active": False}})

        reponse = client.get("/auth/protected-route")
        assert reponse.status_code == 401, reponse.text

        # 3. Réactivation : l'état en base décide, le même jeton est de nouveau accepté
        mongo_access.utilisateurs_collection.update_one({"_id": utilisateur["_id"]}, {"$set": {"is_active": True}})

        reponse = client.get("/auth/protected-route")
        assert reponse.status_code == 200, reponse.text
