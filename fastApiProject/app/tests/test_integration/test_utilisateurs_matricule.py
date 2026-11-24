"""
Test de la persistance et de la gestion des valeurs nulles du champ matricule.
"""
from datetime import datetime, timezone

from app.api.endpoints.users import serialiser_reponse_utilisateur
from app.core.exceptions import DuplicateResourceException
from app.crud.users_crud import UserCRUD
from app.models.users_model import UserCreate, UserDisplay
from bson import ObjectId
from fastapi import status
from pymongo.errors import DuplicateKeyError


def test_la_creation_d_un_utilisateur_enregistre_le_matricule(client, mongo_access, headers_superadmin, suivi_documents):
    """
    Test : la création d'un nouvel utilisateur persiste le matricule sur le document.

    Vérifie que lors de la création d'un utilisateur via UserCRUD.creer_utilisateur(), le
    champ matricule est généré et persisté dans le document en base de données.
    """
    # Création de l'organisme de test
    org = {
        "nom": "MatriculePersistTest Org",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "MATPRS",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    suivi_documents.suivre_document('organismes', res_org.inserted_id)

    # Création d'un nouvel utilisateur via l'endpoint de gestion
    test_email = "matricule.test.user@example.com"
    mongo_access.utilisateurs_collection.delete_many({"email": test_email})

    user_data = {
        "email": test_email,
        "prenom": "Marcel",
        "nom": "Ula",
        "organism_id": org_id,
        "roles": ["Formateur"],
        "password": "SecurePass123!"  # pragma: allowlist secret
    }

    response = client.post(
        "/users/management/create",
        headers=headers_superadmin,
        json=user_data
    )
    assert response.status_code == 201, f"Échec de la création de l'utilisateur : {response.text}"
    resp_json = response.json()

    # Vérifie que le matricule est présent dans la réponse API
    assert "matricule" in resp_json, "matricule manquant dans la réponse"
    returned_matricule = resp_json["matricule"]
    assert returned_matricule is not None, "Le matricule renvoyé est None"
    assert isinstance(returned_matricule, str), f"Le matricule devrait être une chaîne, obtenu {type(returned_matricule)}"
    assert returned_matricule.startswith("MATPRS-"), f"Le matricule devrait commencer par le préfixe MATPRS-, obtenu {returned_matricule}"
    print(f"[OK] La réponse API inclut le matricule : {returned_matricule}")

    # Interroge directement la base pour vérifier la persistance du matricule
    user_from_db = mongo_access.utilisateurs_collection.find_one({"email": test_email})
    assert user_from_db is not None, "Utilisateur introuvable en base"
    suivi_documents.suivre_document('utilisateurs', user_from_db['_id'])

    assert "matricule" in user_from_db, "Le document en base ne contient pas le champ matricule"
    db_matricule = user_from_db["matricule"]
    assert db_matricule is not None, "Le matricule en base est None"
    assert isinstance(db_matricule, str), f"Le matricule en base devrait être une chaîne, obtenu {type(db_matricule)}"
    print(f"[OK] Le document en base a persisté le matricule : {db_matricule}")

    # Vérifie que le matricule de la réponse API correspond à celui de la base
    assert returned_matricule == db_matricule, f"Incohérence : l'API a renvoyé {returned_matricule}, la base a {db_matricule}"
    print("[OK] Le matricule de la réponse API correspond au matricule en base")

    print("\n[OK] TEST RÉUSSI : la création d'un nouvel utilisateur persiste le matricule sur le document")


def test_l_index_unique_refuse_un_matricule_en_doublon(client, mongo_access, headers_superadmin, suivi_documents):
    """
    Test : l'index unique rejette une valeur de matricule en doublon.

    Vérifie que l'index unique creux (sparse) sur le champ matricule empêche les
    valeurs en doublon. Tente d'insérer un second document avec un matricule déjà
    existant, et confirme que MongoDB lève une erreur de clé dupliquée E11000.
    """
    # Création de l'organisme de test
    org = {
        "nom": "DuplicateMatriculeTest Org",
        "adresse": "2 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "DUPMAT",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    suivi_documents.suivre_document('organismes', res_org.inserted_id)

    # Création du premier utilisateur via l'API (génère un matricule unique)
    test_email_1 = "duplicate.test.user1@example.com"
    mongo_access.utilisateurs_collection.delete_many({"email": test_email_1})

    user_data_1 = {
        "email": test_email_1,
        "prenom": "Test",
        "nom": "User1",
        "organism_id": org_id,
        "roles": ["Formateur"],
        "password": "SecurePass123!"  # pragma: allowlist secret
    }

    response_1 = client.post(
        "/users/management/create",
        headers=headers_superadmin,
        json=user_data_1
    )
    assert response_1.status_code == 201, f"Échec de la création du premier utilisateur : {response_1.text}"
    first_user_matricule = response_1.json()["matricule"]

    # Suivi du premier utilisateur pour le nettoyage
    first_user_db = mongo_access.utilisateurs_collection.find_one({"email": test_email_1})
    assert first_user_db is not None, "Le premier utilisateur devrait exister en base après création"
    suivi_documents.suivre_document('utilisateurs', first_user_db['_id'])
    print(f"[OK] Premier utilisateur créé avec le matricule : {first_user_matricule}")

    # Tente désormais d'insérer directement un document avec la MÊME valeur de matricule
    # Cela contourne la logique de génération de l'API et enfreint directement l'index unique
    duplicate_user = {
        "email": "duplicate.test.user2@example.com",
        "prenom": "Test",
        "nom": "User2",
        "organism_id": ObjectId(org_id),
        "roles": ["Formateur"],
        "matricule": first_user_matricule,  # MATRICULE EN DOUBLON
        "password_hash": "fake_hash",  # pragma: allowlist secret
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
    }

    # Tentative d'insertion directe qui devrait déclencher une E11000
    print(f"[OK] Tentative d'insertion d'un matricule en doublon : {first_user_matricule}")
    try:
        result = mongo_access.utilisateurs_collection.insert_one(duplicate_user)
        # Si on arrive ici, l'insertion a réussi (ne devrait pas se produire)
        suivi_documents.suivre_document('utilisateurs', result.inserted_id)
        raise AssertionError("Le matricule en doublon a été inséré sans erreur - l'index ne fonctionne pas !")
    except DuplicateKeyError as e:
        # C'est l'erreur attendue
        error_msg = str(e)
        print("[OK] DuplicateKeyError capturée comme attendu")
        print("\n=== SORTIE BRUTE DE L'EXCEPTION ===")
        print(f"{e.__class__.__name__}: {error_msg}")
        print("=== FIN DE LA SORTIE BRUTE DE L'EXCEPTION ===\n")

        # Vérifie que l'erreur mentionne le champ matricule
        assert "matricule" in error_msg, f"L'erreur devrait mentionner le champ matricule : {error_msg}"
        assert "E11000" in error_msg or "duplicate" in error_msg.lower(), f"L'erreur devrait être une erreur de clé dupliquée : {error_msg}"
        print("[OK] L'erreur identifie correctement matricule comme le champ en doublon")

    print("\n[OK] TEST RÉUSSI : l'index unique rejette correctement le matricule en doublon")


def test_un_utilisateur_historique_sans_matricule_ne_casse_rien(client, mongo_access, headers_superadmin, suivi_documents):
    """
    Test : un utilisateur historique sans champ matricule ne casse rien.

    Vérifie que :
    - Un document sans champ matricule peut coexister (l'index creux le permet)
    - UserDisplay/serialiser_reponse_utilisateur gère correctement l'absence de matricule
    - L'endpoint GET renvoie 200 avec matricule: null dans la réponse
    - Aucune collision avec l'index unique

    Utilise un document dédié aux tests uniquement (sans toucher aux vrais
    enregistrements historiques).
    """
    # Création de l'organisme de test
    org = {
        "nom": "LegacyNullMatriculeTest Org",
        "adresse": "3 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "LEGACYNULL",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    suivi_documents.suivre_document('organismes', res_org.inserted_id)

    # Création d'un document utilisateur historique SANS champ matricule (simule des données antérieures à la fonctionnalité)
    # Note : pas matricule: null, mais la clé n'existe pas du tout
    legacy_user_doc = {
        "email": "legacy.test.user@example.com",
        "prenom": "Legacy",
        "nom": "User",
        "organism_id": ObjectId(org_id),
        "roles": ["Formateur"],
        "hashed_password": "PENDING",  # pragma: allowlist secret
        "is_active": True,
        "is_configured": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
        # NOTE : AUCUN champ matricule : simule un document historique
    }

    # Insertion directe dans MongoDB (en contournant l'API pour simuler des données historiques)
    result = mongo_access.utilisateurs_collection.insert_one(legacy_user_doc)
    legacy_user_id = result.inserted_id
    suivi_documents.suivre_document('utilisateurs', legacy_user_id)
    print(f"[OK] Document utilisateur historique créé sans champ matricule : {legacy_user_id}")

    # Test 1 : l'index creux n'entre pas en collision avec un matricule manquant
    # (si l'insertion réussit sans erreur, l'index creux fonctionne correctement)
    print("[OK] Document inséré avec succès - l'index creux autorise l'absence du champ matricule")

    # Test 2 : interroge la base pour confirmer qu'aucun champ matricule n'existe
    db_user = mongo_access.utilisateurs_collection.find_one({"_id": legacy_user_id})
    assert db_user is not None, "L'utilisateur historique devrait exister en base"
    assert "matricule" not in db_user, "Le document ne devrait PAS avoir de clé matricule du tout"
    print("[OK] La base confirme : aucun champ matricule dans le document historique")

    # Test 3 : UserDisplay/serialiser_reponse_utilisateur gère correctement l'absence de matricule
    # Tente de créer un objet UserDisplay à partir du document de la base
    # Cela teste que le modèle Pydantic peut gérer l'absence du champ matricule
    try:
        user_display = UserDisplay(**db_user)
        print("[OK] UserDisplay créé avec succès à partir du document historique (sans champ matricule)")
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"UserDisplay n'a pas géré correctement l'absence de matricule : {e}")

    # Sérialisation en dictionnaire
    user_display_dict = serialiser_reponse_utilisateur(user_display)
    print("[OK] serialize_user_response exécuté sans erreur")

    # Vérifie que matricule est None dans la réponse sérialisée
    assert "matricule" in user_display_dict, "La réponse devrait inclure la clé matricule"
    assert user_display_dict["matricule"] is None, f"Le matricule devrait être null, obtenu {user_display_dict['matricule']}"
    print("[OK] La réponse sérialisée inclut matricule: null")

    # Test 4 : l'endpoint GET renvoie 200 avec matricule: null
    response = client.get(
        f"/users/management/user/{legacy_user_doc['email']}",
        headers=headers_superadmin
    )
    assert response.status_code == 200, f"L'endpoint GET a échoué avec {response.status_code} : {response.text}"
    response_json = response.json()
    print("[OK] L'endpoint GET a renvoyé HTTP 200")

    assert "matricule" in response_json, "La réponse devrait inclure le champ matricule"
    assert response_json["matricule"] is None, f"Le matricule devrait être null dans la réponse API, obtenu {response_json['matricule']}"
    print("[OK] La réponse API inclut matricule: null")

    # Test 5 : vérifie l'absence d'erreur lors du listing des utilisateurs (qui peut inclure cet utilisateur historique)
    # Cela teste le scénario où une liste d'utilisateurs contient à la fois de nouveaux
    # utilisateurs avec matricule et des utilisateurs historiques sans
    list_response = client.get(
        "/users/management/accessible",
        headers=headers_superadmin
    )
    assert list_response.status_code == 200, f"L'endpoint de liste des utilisateurs a échoué avec {list_response.status_code}"

    # Vérifie que l'utilisateur historique apparaît dans la réponse de la liste
    list_data = list_response.json()
    assert isinstance(list_data, list), f"Réponse en liste attendue, obtenu {type(list_data)}"
    legacy_in_list = False
    for u in list_data:
        if u["email"] == legacy_user_doc["email"]:
            legacy_in_list = True
            break
    assert legacy_in_list, f"Utilisateur historique {legacy_user_doc['email']} introuvable dans la réponse de la liste"
    print("[OK] L'endpoint de liste des utilisateurs a renvoyé HTTP 200 (inclut l'utilisateur historique dans la réponse)")

    # Recherche de notre utilisateur historique dans la réponse et vérifie que matricule est null
    legacy_in_response = None
    for u in list_data:
        if u["email"] == legacy_user_doc["email"]:
            legacy_in_response = u
            break
    assert legacy_in_response is not None, "L'utilisateur historique devrait être dans la réponse de la liste"
    assert legacy_in_response["matricule"] is None, f"Le matricule de l'utilisateur historique devrait être null, obtenu {legacy_in_response['matricule']}"
    print("[OK] Utilisateur historique confirmé dans la réponse de la liste avec matricule: null")

    print("\n[OK][OK][OK] TEST RÉUSSI : un utilisateur historique sans matricule ne casse ni UserDisplay ni les endpoints")


def test_un_matricule_en_doublon_renvoie_409(mongo_access, suivi_documents, monkeypatch):
    """
    Test : une DuplicateKeyError sur le matricule est capturée et convertie en 409 Conflict.

    Vérifie que lorsqu'une création d'utilisateur tente d'insérer un document avec un
    matricule en doublon (violation de l'index unique), la DuplicateKeyError est
    capturée au niveau de la couche CRUD et convertie en DuplicateResourceException
    avec le code HTTP 409, et non une erreur 500 brute.

    Ce test passe directement par la couche service, car la conception du compteur
    atomique empêche de générer deux fois le même matricule en fonctionnement normal.
    """
    # Création de l'organisme de test
    org = {
        "nom": "DuplicateMatriculeTest Org",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "DUPMAT",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    suivi_documents.suivre_document('organismes', res_org.inserted_id)
    print(f"[OK] Organisme de test créé : {org_id}")

    # Simule generer_matricule pour toujours renvoyer la même valeur
    # Cela simule un scénario de collision (en production, le compteur atomique l'empêche)
    fixed_matricule = "DUPMAT-MC-999"
    monkeypatch.setattr(
        "app.crud.users_crud.generer_matricule",
        lambda org_code, prenom, nom: fixed_matricule
    )
    print(f"[OK] generate_matricule simulé pour renvoyer la valeur fixe : {fixed_matricule}")

    # Création du premier utilisateur avec le matricule simulé
    user_crud = UserCRUD()
    user1_data = UserCreate(
        email="duptest.user1@example.com",
        prenom="Duplicate",
        nom="Collision",
        organism_id=org_id,
        password="SecurePass123!"  # pragma: allowlist secret
    )
    result1 = user_crud.creer_utilisateur(user1_data)
    suivi_documents.suivre_document('utilisateurs', result1["_id"])
    assert result1["matricule"] == fixed_matricule, f"Matricule {fixed_matricule} attendu, obtenu {result1['matricule']}"
    print(f"[OK] Premier utilisateur créé avec le matricule : {fixed_matricule}")

    # Vérifie que le document est bien en base
    db_doc1 = mongo_access.utilisateurs_collection.find_one({"email": "duptest.user1@example.com"})
    assert db_doc1 is not None, "Le premier utilisateur devrait exister en base"
    assert db_doc1["matricule"] == fixed_matricule, "Le document en base devrait avoir le matricule"
    print(f"[OK] Vérifié : le premier utilisateur est persisté en base avec le matricule : {db_doc1['matricule']}")

    # Tente de créer un second utilisateur avec le même matricule simulé
    # Cela devrait déclencher une DuplicateKeyError à partir de l'index unique
    user2_data = UserCreate(
        email="duptest.user2@example.com",
        prenom="Different",
        nom="Person",
        organism_id=org_id,
        password="SecurePass123!"  # pragma: allowlist secret
    )

    # Capture la DuplicateResourceException et vérifie ses propriétés
    exception_caught = None
    try:
        user_crud.creer_utilisateur(user2_data)
        assert False, "Aurait dû lever une DuplicateResourceException pour un matricule en doublon"
    except DuplicateResourceException as e:
        exception_caught = e
        print("[OK] DuplicateResourceException capturée comme attendu")

    # Vérifie que l'exception a le bon code de statut HTTP (409)
    assert exception_caught.status_code == status.HTTP_409_CONFLICT, \
        f"Statut 409 attendu, obtenu {exception_caught.status_code}"
    print("[OK] Le code de statut de l'exception est 409 Conflict")

    # Vérifie que le message destiné à l'utilisateur est spécifique au matricule (pas générique)
    assert exception_caught.message == "Matricule already exists", \
        f"Message 'Matricule already exists' attendu, obtenu '{exception_caught.message}'"
    print(f"[OK] Message destiné à l'utilisateur : '{exception_caught.message}'")

    # Vérifie que les détails de log côté serveur incluent la valeur réelle du matricule
    assert fixed_matricule in exception_caught.log_details, \
        f"Les détails de log devraient inclure le matricule {fixed_matricule}, obtenu : {exception_caught.log_details}"
    assert "duptest.user2@example.com" in exception_caught.log_details, \
        f"Les détails de log devraient inclure l'email, obtenu : {exception_caught.log_details}"
    print("[OK] Les détails de log côté serveur incluent le matricule et l'email pour la traçabilité")

    # Vérifie la conversion en HTTPException (ce que l'API renverrait au client)
    http_exc = exception_caught.vers_exception_http()
    assert http_exc.status_code == status.HTTP_409_CONFLICT, \
        f"HTTPException devrait avoir le statut 409, obtenu {http_exc.status_code}"
    assert http_exc.detail == "Matricule already exists", \
        f"Le detail de HTTPException devrait être 'Matricule already exists', obtenu '{http_exc.detail}'"
    print("[OK] Conversion HTTPException correcte (status=409, detail='Matricule already exists')")

    # Vérifie que le second utilisateur n'a PAS été créé en base
    db_doc2 = mongo_access.utilisateurs_collection.find_one({"email": "duptest.user2@example.com"})
    assert db_doc2 is None, "Le second utilisateur ne devrait PAS exister en base (création échouée)"
    print("[OK] Vérifié : le second utilisateur n'a PAS été persisté (création correctement rejetée)")

    print("\n[OK][OK][OK] TEST RÉUSSI : un matricule en doublon renvoie 409 Conflict (pas 500)")
