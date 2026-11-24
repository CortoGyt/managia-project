"""
Test des utilisateurs historiques avec des champs prenom et nom nuls.
Vérifie que les utilisateurs aux noms nuls ne sont pas omis silencieusement des réponses.
"""
from datetime import datetime, timezone

from app.api.endpoints.users import serialiser_reponse_utilisateur
from app.models.users_model import UserDisplay
from bson import ObjectId


def test_un_utilisateur_historique_sans_prenom_ni_nom_ne_casse_rien(client, mongo_access, headers_superadmin, suivi_documents):
    """
    Test : un utilisateur historique avec prenom: null et nom: null ne casse pas l'API.

    Vérifie que :
    - Un document avec prenom: null et nom: null peut être inséré (aucune erreur de validation)
    - UserDisplay/serialiser_reponse_utilisateur gère correctement les noms nuls
    - L'endpoint GET renvoie 200 avec prenom: null, nom: null dans la réponse
    - L'utilisateur apparaît dans la réponse de la liste /users/ (pas omis silencieusement)

    Utilise un document dédié aux tests uniquement, avec un matricule valide
    (pour isoler ce test du chantier sur le matricule).
    """
    # Création de l'organisme de test
    org = {
        "nom": "LegacyNullNamesTest Org",
        "adresse": "4 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "NULLNM",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    suivi_documents.suivre_document('organismes', res_org.inserted_id)
    print(f"[OK] Organisme de test créé : {org_id}")

    # Création d'un document utilisateur historique avec prenom et nom nuls (simule des données antérieures à la fonctionnalité)
    # Inclut un matricule valide (pour isoler ce test du chantier sur le matricule)
    legacy_user_doc = {
        "email": "legacy.null.names@example.com",
        "prenom": None,  # NUL (pas manquant, explicitement nul)
        "nom": None,     # NUL (pas manquant, explicitement nul)
        "organism_id": ObjectId(org_id),
        "roles": ["Formateur"],
        "matricule": "NULLNM-NN-001",  # Matricule valide
        "hashed_password": "PENDING",  # pragma: allowlist secret
        "is_active": True,
        "is_configured": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
    }

    # Insertion directe dans MongoDB (en contournant l'API pour simuler des données historiques)
    result = mongo_access.utilisateurs_collection.insert_one(legacy_user_doc)
    legacy_user_id = result.inserted_id
    suivi_documents.suivre_document('utilisateurs', legacy_user_id)
    print(f"[OK] Document utilisateur historique créé avec prenom et nom nuls : {legacy_user_id}")

    # Test 1 : vérifie que le document a bien été inséré (aucune erreur de validation)
    db_user = mongo_access.utilisateurs_collection.find_one({"_id": legacy_user_id})
    assert db_user is not None, "L'utilisateur historique devrait exister en base"
    assert db_user["prenom"] is None, "Le document devrait avoir prenom: null"
    assert db_user["nom"] is None, "Le document devrait avoir nom: null"
    assert db_user["matricule"] == "NULLNM-NN-001", "Le document devrait avoir un matricule valide"
    print("[OK] La base confirme : prenom et nom sont nuls, le matricule est valide")

    # Test 2 : UserDisplay/serialiser_reponse_utilisateur gère correctement les noms nuls
    # Tente de créer un objet UserDisplay à partir du document de la base
    try:
        user_display = UserDisplay(**db_user)
        print("[OK] UserDisplay créé avec succès à partir du document historique (prenom/nom nuls)")
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"UserDisplay n'a pas géré correctement prenom/nom nuls : {e}")

    # Sérialisation en dictionnaire
    user_display_dict = serialiser_reponse_utilisateur(user_display)
    print("[OK] serialize_user_response exécuté sans erreur")

    # Vérifie que prenom et nom sont None dans la réponse sérialisée
    assert "prenom" in user_display_dict, "La réponse devrait inclure le champ prenom"
    assert user_display_dict["prenom"] is None, f"prenom devrait être null, obtenu {user_display_dict['prenom']}"
    assert "nom" in user_display_dict, "La réponse devrait inclure le champ nom"
    assert user_display_dict["nom"] is None, f"nom devrait être null, obtenu {user_display_dict['nom']}"
    print("[OK] La réponse sérialisée inclut prenom: null, nom: null")

    # Test 3 : l'endpoint GET renvoie 200 avec des noms nuls
    response = client.get(
        f"/users/management/user/{legacy_user_doc['email']}",
        headers=headers_superadmin
    )
    assert response.status_code == 200, f"L'endpoint GET a échoué avec {response.status_code} : {response.text}"
    response_json = response.json()
    print("[OK] L'endpoint GET a renvoyé HTTP 200")

    assert "prenom" in response_json, "La réponse devrait inclure le champ prenom"
    assert response_json["prenom"] is None, f"prenom devrait être null dans la réponse API, obtenu {response_json['prenom']}"
    assert "nom" in response_json, "La réponse devrait inclure le champ nom"
    assert response_json["nom"] is None, f"nom devrait être null dans la réponse API, obtenu {response_json['nom']}"
    assert response_json["matricule"] == "NULLNM-NN-001", "Le matricule devrait être présent"
    print("[OK] La réponse API inclut prenom: null, nom: null, matricule: NULLNM-NN-001")

    # Test 4 : l'utilisateur apparaît dans la réponse de la liste /users/management/accessible (pas omis silencieusement)
    list_response = client.get(
        "/users/management/accessible",
        headers=headers_superadmin
    )
    assert list_response.status_code == 200, f"L'endpoint de liste des utilisateurs a échoué avec {list_response.status_code}"
    list_data = list_response.json()
    assert isinstance(list_data, list), f"Réponse en liste attendue, obtenu {type(list_data)}"
    print("[OK] L'endpoint de liste des utilisateurs a renvoyé HTTP 200")

    # Recherche de l'utilisateur historique dans la réponse de la liste
    legacy_in_list = False
    for u in list_data:
        if u["email"] == legacy_user_doc["email"]:
            legacy_in_list = True
            break
    assert legacy_in_list, f"Utilisateur historique {legacy_user_doc['email']} introuvable dans la réponse de la liste"
    print("[OK] Utilisateur historique trouvé dans la réponse de la liste")

    # Vérifie que les champs nuls de l'utilisateur apparaissent correctement dans la liste
    legacy_in_response = None
    for u in list_data:
        if u["email"] == legacy_user_doc["email"]:
            legacy_in_response = u
            break
    assert legacy_in_response is not None, "L'utilisateur historique devrait être dans la réponse de la liste"
    assert legacy_in_response["prenom"] is None, f"prenom devrait être null dans la liste, obtenu {legacy_in_response['prenom']}"
    assert legacy_in_response["nom"] is None, f"nom devrait être null dans la liste, obtenu {legacy_in_response['nom']}"
    assert legacy_in_response["matricule"] == "NULLNM-NN-001", "Le matricule devrait être correct"
    print("[OK] Utilisateur historique confirmé dans la réponse de la liste avec prenom: null, nom: null")

    print("\n[OK][OK][OK] TEST RÉUSSI : un utilisateur historique avec prenom/nom nuls ne casse ni UserDisplay ni les endpoints")
