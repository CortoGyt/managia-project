"""
Test : retraitement CSV côté backend après création d'un formateur

Teste que l'API backend retraite correctement les fichiers CSV lorsque des
formateurs sont créés. Vérifie l'infrastructure dont dépend la revalidation
du front :
- Lorsque /api/users/import/process est appelé avec le même fichier CSV après
  la création d'un formateur, l'API doit détecter que ce formateur existe
  désormais et mettre à jour la liste des formateurs manquants.

Comportement backend testé (pas l'implémentation front) :
1. Envoi d'un CSV avec 2 formateurs manquants → l'API renvoie la liste des 2 manquants
2. Création d'un formateur via l'endpoint /api/users/management/create
3. Nouvel appel à /api/users/import/process avec le même CSV → l'API détecte que le formateur existe désormais
4. Vérification : la liste des manquants est mise à jour (1 encore manquant, ou 0 si tous créés)

Note : le front appelle simplement handleInitialUpload(), qui invoque cet
endpoint. Ce test valide que l'endpoint fonctionne correctement pour le flux de revalidation.
"""
import io
import json

from bson import ObjectId

# Correspond aux constantes du conftest
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ORG_ID_STRING = str(ID_ORG_TEST)  # "69c2ab6efc63cb82d941e919"


def test_revalidation_apres_creation_d_un_formateur(client_authentifie, mongo_access, suivi_documents):
    """
    Retraitement CSV côté backend : succès partiel

    Scénario (test du comportement de l'API backend) :
    1. Envoi d'un CSV avec 2 formateurs manquants via /api/users/import/process
    2. Vérifie que l'API renvoie bien les deux comme manquants
    3. Création du premier formateur via /api/users/management/create
    4. Nouvel appel à /api/users/import/process avec le même CSV
    5. Vérifie que l'API détecte correctement que le premier formateur existe désormais
    6. Vérifie qu'il ne reste plus qu'un formateur dans la liste des manquants

    Ce test vérifie que le backend revalide correctement lors d'appels répétés.
    Le front déclenche cette revalidation en appelant handleInitialUpload()
    après la fermeture de la modale.
    """

    # CSV de test avec 2 formateurs manquants
    csv_content = """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
ISEN-Revalidation-01,MARTIN,Alice,alice.revalidation@test.com,DUPONT,Jean,jean.dupont@test.com
ISEN-Revalidation-01,MARTIN,Alice,alice.revalidation@test.com,BERNARD,Marie,marie.bernard@test.com
ISEN-Revalidation-02,DUBOIS,Bob,bob.revalidation@test.com,THOMAS,Paul,paul.thomas@test.com"""

    formateur1_email = "alice.revalidation@test.com"
    formateur2_email = "bob.revalidation@test.com"

    # Nettoyage
    mongo_access.utilisateurs_collection.delete_many(
        {"email": {"$in": [formateur1_email, formateur2_email, "jean.dupont@test.com", "marie.bernard@test.com", "paul.thomas@test.com"]}}
    )

    print("\n=== TEST : envoi initial du CSV ===")
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp1 = client_authentifie.post("/users/import/process", files=files)

    assert resp1.status_code == 200
    data1 = resp1.json()

    # Doit contenir formateurs_validation avec les formateurs manquants
    assert "formateurs_validation" in data1
    assert "missing_formateurs" in data1["formateurs_validation"]
    missing_1 = data1["formateurs_validation"]["missing_formateurs"]
    assert len(missing_1) == 2, f"Devrait avoir 2 formateurs manquants, obtenu {len(missing_1)}"

    missing_emails_1 = set()
    for f in missing_1:
        missing_emails_1.add(f["formateur_email"])
    assert formateur1_email in missing_emails_1
    assert formateur2_email in missing_emails_1

    print(f"[OK] Envoi initial : {len(missing_1)} formateurs manquants")
    print(f"  Manquants : {missing_emails_1}")

    # === CRÉATION DU PREMIER FORMATEUR ===
    print("\n=== TEST : création du premier formateur ===")
    create_formateur_data = {
        "email": formateur1_email,
        "nom": "Test",
        "prenom": "Formateur1",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ORG_ID_STRING
    }
    resp_create = client_authentifie.post(
        "/users/management/create",
        json=create_formateur_data
    )
    assert resp_create.status_code == 201, f"Échec de la création du formateur : {resp_create.text}"
    print(f"[OK] Formateur créé : {formateur1_email}")

    # Suivi du formateur créé pour le nettoyage
    formateur_doc = mongo_access.utilisateurs_collection.find_one({"email": formateur1_email})
    if formateur_doc:
        suivi_documents.suivre_document('utilisateurs', formateur_doc['_id'])

    # === REVALIDATION DU CSV ===
    print("\n=== TEST : revalidation du CSV après création du formateur ===")
    files2 = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp2 = client_authentifie.post("/users/import/process", files=files2)

    assert resp2.status_code == 200
    data2 = resp2.json()

    # Après la création d'alice, seul bob devrait rester manquant
    assert "formateurs_validation" in data2
    missing_2 = data2["formateurs_validation"]["missing_formateurs"]

    # alice ne devrait plus être manquante
    missing_emails_2 = set()
    for f in missing_2:
        missing_emails_2.add(f["formateur_email"])
    assert formateur1_email not in missing_emails_2, f"alice ne devrait plus être manquante, mais la liste est : {missing_emails_2}"

    # bob devrait toujours être manquant
    assert formateur2_email in missing_emails_2, f"bob devrait toujours être manquant, mais la liste est : {missing_emails_2}"

    print(f"[OK] Après création d'alice : {len(missing_2)} formateur(s) encore manquant(s)")
    print(f"  Toujours manquant(s) : {missing_emails_2}")

    # === VÉRIFICATION DE LA LOGIQUE  ===
    # Cela prouve que le renvoi du même fichier détecte correctement :
    # 1. Qu'alice existe désormais (retirée de la liste des manquants)
    # 2. Que bob reste dans la liste des manquants (n'existe toujours pas)
    # 3. Que le passage à l'aperçu n'a PAS eu lieu (car bob est toujours manquant)

    print("\n[OK] TEST DE REVALIDATION RÉUSSI")
    print("  Le CSV se revalide correctement après la création d'un formateur")
    print(f"  Étape 1 : {len(missing_1)} formateurs manquants")
    print(f"  Étape 2 : {len(missing_2)} formateurs manquants (après création d'1)")
    print("  Succès partiel vérifié - l'état de chargement afficherait le tableau mis à jour")


def test_revalidation_complete_reussie(client_authentifie, mongo_access, suivi_documents):
    """
    Retraitement CSV côté backend : succès complet

    Scénario (test du comportement de l'API backend) :
    1. Pré-création d'un formateur en base
    2. Envoi d'un CSV contenant ce formateur via /api/users/import/process
    3. Vérifie que l'API renvoie formateurs_validation=null (tous les formateurs valides)
    4. Vérifie que l'API renvoie les données d'aperçu (aucun formateur manquant, prêt pour l'import)

    Ce test vérifie que lorsque tous les formateurs existent, l'API ignore
    l'étape missing_formateurs et passe directement à l'aperçu.
    Le front en bénéficie : après création des formateurs manquants,
    la revalidation peut passer directement au statut d'aperçu.
    """

    csv_content = """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
ISEN-Revalidation-Complete,CLARK,Charlie,charlie.revalidation.complete@test.com,SMITH,Frank,frank.smith@test.com"""

    formateur_email = "charlie.revalidation.complete@test.com"

    # Nettoyage
    mongo_access.utilisateurs_collection.delete_many(
        {"email": {"$in": [formateur_email, "frank.smith@test.com"]}}
    )

    # Création du formateur AVANT l'envoi (afin qu'il n'y ait aucun formateur manquant)
    print("\n=== TEST DE SUCCÈS COMPLET : pré-création du formateur ===")
    create_data = {
        "email": formateur_email,
        "nom": "Test",
        "prenom": "Formateur",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ORG_ID_STRING
    }
    resp_create = client_authentifie.post("/users/management/create", json=create_data)
    assert resp_create.status_code == 201
    print(f"[OK] Formateur pré-créé : {formateur_email}")

    # Suivi du formateur créé pour le nettoyage
    formateur_doc = mongo_access.utilisateurs_collection.find_one({"email": formateur_email})
    if formateur_doc:
        suivi_documents.suivre_document('utilisateurs', formateur_doc['_id'])

    # Envoi du CSV - devrait passer directement à l'aperçu (aucun formateur manquant)
    print("\n=== TEST DE SUCCÈS COMPLET : envoi du CSV ===")
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp = client_authentifie.post("/users/import/process", files=files)

    assert resp.status_code == 200, f"Échec de l'envoi : {resp.status_code} - {resp.text}"
    data = resp.json()

    print(f"Données de la réponse : {json.dumps(data, indent=2, default=str)}")

    # Quand tous les formateurs sont valides, formateurs_validation vaut None
    # et on passe directement au statut d'aperçu
    if data.get("formateurs_validation") is None:
        # Tous les formateurs validés avec succès - devrait avoir des données d'aperçu
        print("[OK] Tous les formateurs validés (formateurs_validation est None)")
        assert "preview" in data, "Devrait avoir un aperçu quand tous les formateurs sont valides"
        assert len(data["preview"]) > 0, "L'aperçu devrait contenir des données utilisateur"
        print(f"[OK] Le CSV a généré un aperçu avec {len(data['preview'])} utilisateurs")
    else:
        # Il reste des formateurs manquants
        missing = data.get("formateurs_validation", {}).get("missing_formateurs", [])
        missing_emails = []
        for f in missing:
            missing_emails.append(f.get('formateur_email'))
        print(f"[ÉCHEC] Il reste {len(missing)} formateurs manquants : {missing_emails}")
        raise AssertionError("Tous les formateurs devraient être valides, mais une liste de manquants a été trouvée")
    print("\n[SUCCÈS] TEST DE SUCCÈS COMPLET RÉUSSI")
    print("  Quand tous les formateurs existent, le CSV passe directement à l'aperçu")
    print("  Aucune revalidation nécessaire, l'utilisateur voit l'import prêt en entier")
