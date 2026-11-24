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

    def test_formateurs_les_deux_homonymes_apparaissent_separement(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que les deux utilisateurs au nom identique apparaissent dans la
        réponse de /formaturs comme des entrées distinctes.

        Valide :
        - Les deux utilisateurs sont renvoyés (pas fusionnés silencieusement)
        - Chacun a un _id et un email distincts
        - La réponse est correctement formatée
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        # Utilise le jeton SuperAdmin pour accéder à tous les formateurs, tous organismes confondus
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        response = client.get("/users/management/formaturs", headers=headers)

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

        assert user1_resp is not None, f"Utilisateur 1 (email={user1_doc['email']}) introuvable dans la réponse"
        assert user2_resp is not None, f"Utilisateur 2 (email={user2_doc['email']}) introuvable dans la réponse"

        # Vérifie qu'ils sont distincts (_id différent)
        assert user1_resp["id"] != user2_resp["id"], "Les utilisateurs devraient avoir des ID différents malgré le même nom"

        print("\n[OK] Les deux utilisateurs apparaissent comme des entrées distinctes dans la réponse de /formaturs")
        print(f"   ID utilisateur 1 : {user1_resp['id']}")
        print(f"   ID utilisateur 2 : {user2_resp['id']}")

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

    def test_formateurs_le_scenario_de_nom_en_doublon_est_present(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Confirme que le scénario de nom en doublon est bien présent dans les données :
        les deux utilisateurs ont nom="Dupont" et prenom="Jean".

        Valide :
        - La fixture a correctement créé le scénario de nom identique
        - L'endpoint renvoie ces champs de nom intacts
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

        assert user1_resp is not None and user2_resp is not None

        # Vérifie les noms identiques
        assert user1_resp["nom"] == user1_doc["nom"], "Incohérence sur le nom de l'utilisateur 1"
        assert user1_resp["prenom"] == user1_doc["prenom"], "Incohérence sur le prénom de l'utilisateur 1"

        assert user2_resp["nom"] == user2_doc["nom"], "Incohérence sur le nom de l'utilisateur 2"
        assert user2_resp["prenom"] == user2_doc["prenom"], "Incohérence sur le prénom de l'utilisateur 2"

        # Confirme qu'ils sont identiques
        assert user1_resp["nom"] == user2_resp["nom"], "Les utilisateurs devraient avoir un nom identique"
        assert user1_resp["prenom"] == user2_resp["prenom"], "Les utilisateurs devraient avoir un prénom identique"

        print("\n[OK] Les deux utilisateurs ont un nom/prénom identiques (confirmant le scénario de nom en doublon) :")
        print(f"   Utilisateur 1 : {user1_resp['prenom']} {user1_resp['nom']}")
        print(f"   Utilisateur 2 : {user2_resp['prenom']} {user2_resp['nom']}")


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

    def test_accessibles_le_back_renvoie_les_deux_homonymes_pour_la_recherche_du_front(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Confirme que le backend renvoie les deux utilisateurs distinctement, validant
        la précondition nécessaire à la recherche/au filtrage côté client sur le front.

        NOTE : ce test ne simule PAS la logique de recherche du front (qui filtre sur
        email, nom, prenom, matricule). Il vérifie seulement que le backend renvoie les
        deux utilisateurs comme des entrées séparées, ce qui est le prérequis pour que
        toute recherche côté front puisse fonctionner.

        Si le backend fusionne/perd un utilisateur, aucune recherche côté client ne peut
        le récupérer.
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        # Compte combien de nos utilisateurs de test apparaissent
        matching_users = []
        for u in users:
            if u["email"] in [user1_doc["email"], user2_doc["email"]]:
                matching_users.append(u)

        assert len(matching_users) == 2, \
            f"Exactement 2 utilisateurs correspondants attendus, {len(matching_users)} obtenus. " \
            f"Le backend doit renvoyer les deux distinctement pour que la recherche côté front fonctionne."

        # Vérifie qu'ils ont des emails différents (enregistrements distincts)
        emails = set()
        for u in matching_users:
            emails.add(u["email"])
        assert len(emails) == 2, "Les utilisateurs devraient avoir des emails différents"

        print("\n[OK] Le backend renvoie les deux utilisateurs distinctement (précondition pour la recherche côté front) :")
        print(f"   {len(matching_users)} utilisateurs trouvés")
        print(f"   Emails distincts : {emails}")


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

    def test_aucun_homonyme_n_a_un_matricule_nul_ou_absent(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que le matricule n'est jamais nul/manquant pour l'un ou l'autre utilisateur.

        Un schéma de bug courant serait :
        - Le matricule d'un utilisateur est correct
        - Le matricule de l'autre est nul/manquant (perdu pendant la récupération/sérialisation)

        Ce test vérifie que les deux sont présents et non nuls.
        """
        user1_doc, user2_doc = utilisateurs_homonymes_matricule

        # Teste les deux endpoints
        for endpoint_name, endpoint_path, role_key in [
            ("formaturs", "/users/management/formaturs", "superadmin"),
            ("accessible", "/users/management/accessible", "admin"),
        ]:
            headers = {"Authorization": f"Bearer {tokens_de_connexion[role_key]}"}

            response = client.get(endpoint_path, headers=headers)
            assert response.status_code == 200, f"{endpoint_name} a renvoyé {response.status_code}"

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

            assert user1_resp is not None, f"Utilisateur 1 introuvable dans {endpoint_name}"
            assert user2_resp is not None, f"Utilisateur 2 introuvable dans {endpoint_name}"

            # Vérifie que le champ matricule existe et n'est pas nul
            assert "matricule" in user1_resp, f"Champ 'matricule' manquant pour l'utilisateur 1 dans {endpoint_name}"
            assert "matricule" in user2_resp, f"Champ 'matricule' manquant pour l'utilisateur 2 dans {endpoint_name}"

            assert user1_resp["matricule"] is not None, f"Le matricule de l'utilisateur 1 est nul dans {endpoint_name}"
            assert user2_resp["matricule"] is not None, f"Le matricule de l'utilisateur 2 est nul dans {endpoint_name}"

            print(f"\n[SUCCÈS] Endpoint {endpoint_name} : les deux matricules sont présents (ni nuls, ni manquants)")
            print(f"   Matricule utilisateur 1 : {user1_resp['matricule']}")
            print(f"   Matricule utilisateur 2 : {user2_resp['matricule']}")

    def test_les_matricules_ne_sont_pas_echanges_entre_homonymes(
        self, client, tokens_de_connexion, utilisateurs_homonymes_matricule
    ):
        """
        Vérifie que les matricules ne sont pas échangés entre utilisateurs (un bug subtil mais sérieux).

        Valide :
        - Chaque utilisateur a SON PROPRE matricule, pas celui de l'autre
        - Plus précisément : l'association email → matricule est préservée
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

        fixture_user1_email = user1_doc["email"]
        fixture_user1_matricule = user1_doc["matricule"]
        fixture_user2_email = user2_doc["email"]
        fixture_user2_matricule = user2_doc["matricule"]

        # Vérifie l'absence d'échange : la réponse de l'utilisateur 1 a bien le matricule de l'utilisateur 1, pas celui de l'utilisateur 2
        assert user1_resp["matricule"] == fixture_user1_matricule, \
            f"Matricule de l'utilisateur 1 échangé : attendu {fixture_user1_matricule}, obtenu {user1_resp['matricule']}"
        assert user1_resp["matricule"] != fixture_user2_matricule, \
            f"L'utilisateur 1 a le matricule de l'utilisateur 2 ! Attendu {fixture_user1_matricule}, obtenu {user1_resp['matricule']}"

        # Vérifie l'absence d'échange : la réponse de l'utilisateur 2 a bien le matricule de l'utilisateur 2, pas celui de l'utilisateur 1
        assert user2_resp["matricule"] == fixture_user2_matricule, \
            f"Matricule de l'utilisateur 2 échangé : attendu {fixture_user2_matricule}, obtenu {user2_resp['matricule']}"
        assert user2_resp["matricule"] != fixture_user1_matricule, \
            f"L'utilisateur 2 a le matricule de l'utilisateur 1 ! Attendu {fixture_user2_matricule}, obtenu {user2_resp['matricule']}"

        print("\n[SUCCÈS] Les matricules ne sont pas échangés entre utilisateurs :")
        print(f"   {fixture_user1_email} → {user1_resp['matricule']} [OK]")
        print(f"   {fixture_user2_email} → {user2_resp['matricule']} [OK]")
