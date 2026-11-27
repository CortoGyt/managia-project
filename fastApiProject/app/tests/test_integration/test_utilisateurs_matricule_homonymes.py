"""
Test : désambiguïsation du matricule des utilisateurs - Validation de l'API backend

Vérifie que le backend gère correctement des utilisateurs ayant un nom+prénom
identiques mais des matricules distincts, garantissant l'absence de collision,
d'échange ou de fusion de données sur :
  - GET /users/management/formaturs
  - GET /users/management/accessible

Cela valide la précondition nécessaire au bon fonctionnement de la recherche/
de l'affichage côté front.

Scénario : deux utilisateurs Formateur nommés tous deux "Jean Dupont" mais avec
des matricules différents
  - Utilisateur 1 : Jean Dupont, matricule="TEST-FO-DUP-001"
  - Utilisateur 2 : Jean Dupont, matricule="TEST-FO-DUP-002"
"""


class TestEndpointDesFormateurs:
    """GET /users/management/formaturs - Filtrage par rôle Formateur"""

    def test_formateurs_chaque_matricule_est_attribue_au_bon_utilisateur(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que chaque utilisateur a le bon matricule (ni échangé, ni fusionné, ni manquant).

        Valide :
        - L'utilisateur 1 a le matricule="TEST-FO-DUP-001"
        - L'utilisateur 2 a le matricule="TEST-FO-DUP-002"
        - Les deux matricules sont présents (ni nuls, ni manquants)
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        response = client.get("/users/management/formaturs", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = None
        for u in users:
            if u["email"] == user1_doc["email"]:
                user1_resp = u
                break
        user2_resp = None
        for u in users:
            if u["email"] == user2_doc["email"]:
                user2_resp = u
                break

        # Vérifie que les deux ont été trouvés
        assert user1_resp is not None and user2_resp is not None

        # Vérifie les matricules corrects
        assert user1_resp["matricule"] == user1_doc["matricule"], \
            f"Matricule de l'utilisateur 1 incohérent : attendu '{user1_doc['matricule']}', obtenu '{user1_resp.get('matricule')}'"

        assert user2_resp["matricule"] == user2_doc["matricule"], \
            f"Matricule de l'utilisateur 2 incohérent : attendu '{user2_doc['matricule']}', obtenu '{user2_resp.get('matricule')}'"

        # Vérifie qu'aucun n'est nul/manquant
        assert user1_resp["matricule"] is not None, "Le matricule de l'utilisateur 1 ne devrait pas être nul"
        assert user2_resp["matricule"] is not None, "Le matricule de l'utilisateur 2 ne devrait pas être nul"

        print("\n[OK] Matricules correctement attribués par utilisateur dans /formaturs :")
        print(f"   Utilisateur 1 ({user1_resp['email']}) : matricule={user1_resp['matricule']}")
        print(f"   Utilisateur 2 ({user2_resp['email']}) : matricule={user2_resp['matricule']}")


class TestEndpointDesUtilisateursAccessibles:
    """GET /users/management/accessible - Utilisateurs accessibles pour l'organisme/le groupe de l'utilisateur courant"""

    def test_accessibles_les_deux_homonymes_apparaissent_separement(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que les deux utilisateurs au nom identique apparaissent dans
        /management/accessible comme des entrées distinctes.

        Valide :
        - Les deux utilisateurs sont renvoyés (pas fusionnés)
        - Chacun a un _id et un email distincts
        - La réponse inclut les champs enrichis (organism_name, group_names)
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        # Utilise le jeton Admin (peut accéder aux utilisateurs de son propre organisme)
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)

        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

        users = response.json()
        assert isinstance(users, list), "La réponse devrait être une liste d'utilisateurs"

        # Recherche de nos deux utilisateurs de test par email
        user1_resp = None
        for u in users:
            if u["email"] == user1_doc["email"]:
                user1_resp = u
                break
        user2_resp = None
        for u in users:
            if u["email"] == user2_doc["email"]:
                user2_resp = u
                break

        assert user1_resp is not None, "Utilisateur 1 introuvable dans la réponse de /accessible"
        assert user2_resp is not None, "Utilisateur 2 introuvable dans la réponse de /accessible"

        # Vérifie qu'ils sont distincts (_id différent)
        assert user1_resp["id"] != user2_resp["id"], "Les utilisateurs devraient avoir des ID différents malgré le même nom"

        # Vérifie la présence des champs enrichis
        assert "organism_name" in user1_resp, "Devrait inclure organism_name"
        assert "group_names" in user1_resp, "Devrait inclure group_names"
        assert "organism_name" in user2_resp, "Devrait inclure organism_name"
        assert "group_names" in user2_resp, "Devrait inclure group_names"

        print("\n[OK] Les deux utilisateurs apparaissent comme des entrées distinctes dans la réponse de /accessible")
        print(f"   ID utilisateur 1 : {user1_resp['id']}")
        print(f"   ID utilisateur 2 : {user2_resp['id']}")

    def test_accessibles_chaque_matricule_est_attribue_au_bon_utilisateur(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que chaque utilisateur de /accessible a le bon matricule (ni échangé, ni fusionné).

        Valide :
        - L'utilisateur 1 a le bon matricule de la fixture
        - L'utilisateur 2 a le bon matricule de la fixture
        - Aucun n'est nul/manquant/échangé
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = None
        for u in users:
            if u["email"] == user1_doc["email"]:
                user1_resp = u
                break
        user2_resp = None
        for u in users:
            if u["email"] == user2_doc["email"]:
                user2_resp = u
                break

        assert user1_resp is not None and user2_resp is not None

        # Vérifie les matricules corrects
        assert user1_resp["matricule"] == user1_doc["matricule"], \
            f"Matricule de l'utilisateur 1 incohérent : attendu '{user1_doc['matricule']}', obtenu '{user1_resp.get('matricule')}'"

        assert user2_resp["matricule"] == user2_doc["matricule"], \
            f"Matricule de l'utilisateur 2 incohérent : attendu '{user2_doc['matricule']}', obtenu '{user2_resp.get('matricule')}'"

        # Vérifie qu'aucun n'est nul/manquant
        assert user1_resp["matricule"] is not None, "Le matricule de l'utilisateur 1 ne devrait pas être nul"
        assert user2_resp["matricule"] is not None, "Le matricule de l'utilisateur 2 ne devrait pas être nul"

        print("\n[OK] Matricules correctement attribués par utilisateur dans /accessible :")
        print(f"   Utilisateur 1 ({user1_resp['email']}) : matricule={user1_resp['matricule']}")
        print(f"   Utilisateur 2 ({user2_resp['email']}) : matricule={user2_resp['matricule']}")


class TestIntegriteDesMatricules:
    """Test explicite d'absence de collision de données - vérifie qu'aucune donnée n'est jamais perdue/fusionnée"""

    def test_les_homonymes_ont_des_identifiants_distincts(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que malgré un nom+prénom identiques, chaque utilisateur a un _id distinct.

        Cela valide que les ObjectId MongoDB sont correctement préservés et renvoyés,
        c'est-à-dire qu'aucune fusion ou déduplication accidentelle par nom n'a lieu côté serveur.
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = None
        for u in users:
            if u["email"] == user1_doc["email"]:
                user1_resp = u
                break
        user2_resp = None
        for u in users:
            if u["email"] == user2_doc["email"]:
                user2_resp = u
                break

        assert user1_resp is not None and user2_resp is not None

        # Récupère les données de la fixture (en chaînes pour comparaison)
        user1_fixture_id = str(user1_doc["_id"])
        user2_fixture_id = str(user2_doc["_id"])

        # Vérifie que l'API renvoie les bons ID pour chaque utilisateur
        assert user1_resp["id"] == user1_fixture_id, \
            f"ID de l'utilisateur 1 incohérent : attendu {user1_fixture_id}, obtenu {user1_resp['id']}"
        assert user2_resp["id"] == user2_fixture_id, \
            f"ID de l'utilisateur 2 incohérent : attendu {user2_fixture_id}, obtenu {user2_resp['id']}"

        # Vérifie qu'ils sont différents
        assert user1_fixture_id != user2_fixture_id, "La fixture devrait créer des ID distincts"
        assert user1_resp["id"] != user2_resp["id"], "L'API devrait renvoyer des ID distincts"

        print("\n[SUCCÈS] Les deux utilisateurs ont des valeurs _id distinctes malgré des noms identiques :")
        print(f"   ID utilisateur 1 : {user1_resp['id']}")
        print(f"   ID utilisateur 2 : {user2_resp['id']}")
