"""
Tests de validation des formateurs pour l'import CSV
=====================================================

Tests vérifiant que l'import CSV valide l'existence de tous les formateurs en
base au stade de l'aperçu, en rejetant les imports avec des formateurs manquants
avant que toute donnée n'atteigne le stade de confirmation. Cela évite l'omission
silencieuse d'élèves.

Schéma : reprend le principe de validation à blanc (dry-run) d'un script de
migration avant d'appliquer les changements.
"""

import json
from datetime import datetime, timezone

from app.services.csv_service import CsvService
from app.tests.conftest import ID_ORG_TEST


class TestValidationDesFormateursDansLApercu:
    """
    Vérifie que l'endpoint /process valide l'existence des formateurs et
    renvoie un rapport de validation détaillé si certains sont manquants.
    """

    def test_traitement_avec_tous_les_formateurs_existants_renvoie_l_apercu(
        self, client_authentifie, mongo_access, suivi_documents
    ):
        """
        POST /csv/process avec tous les formateurs existants doit renvoyer
        success=true avec les données d'aperçu.
        """
        # Création de l'organisme de test
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc)
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        suivi_documents.suivre_document('organismes', org_id)

        # Création des formateurs en base
        formateur1_email = "jean.dupont@example.com"
        formateur2_email = "marie.martin@example.com"

        formateur1 = {
            "email": formateur1_email,
            "nom": "DUPONT",
            "prenom": "Jean",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": ID_ORG_TEST,
            "matricule": "TEST-XX-001",
            "created_at": datetime.now(timezone.utc),
        }
        formateur2 = {
            "email": formateur2_email,
            "nom": "MARTIN",
            "prenom": "Marie",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": ID_ORG_TEST,
            "matricule": "TEST-XX-002",
            "created_at": datetime.now(timezone.utc),
        }

        res1 = mongo_access.utilisateurs_collection.insert_one(formateur1)
        res2 = mongo_access.utilisateurs_collection.insert_one(formateur2)
        suivi_documents.suivre_document('utilisateurs', res1.inserted_id)
        suivi_documents.suivre_document('utilisateurs', res2.inserted_id)

        # Création d'un CSV avec des formateurs existants
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"Group1,DUPONT,Jean,{formateur1_email},ELEVE1,Alice,alice@example.com\n"
            f"Group2,MARTIN,Marie,{formateur2_email},ELEVE2,Bob,bob@example.com\n"
        )

        # POST vers l'endpoint /process
        files = {"file": ("test_valid.csv", csv_content, "text/csv")}
        response = client_authentifie.post("/users/import/process", files=files)

        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

        resp_json = response.json()
        print("\n=== APERÇU AVEC FORMATEURS VALIDES ===")
        print(json.dumps(resp_json, indent=2, default=str))

        # Vérifie la structure de la réponse
        assert resp_json.get("success") is True, "L'aperçu devrait réussir avec des formateurs valides"
        assert isinstance(resp_json.get("preview"), list), "Devrait contenir des données d'aperçu"
        assert len(resp_json.get("preview", [])) > 0, "L'aperçu devrait contenir des lignes"
        assert resp_json.get("formateurs_validation") is None, "Ne devrait pas avoir de rapport de validation quand tous les formateurs existent"

    def test_traitement_avec_formateurs_manquants_renvoie_un_rapport_de_validation(
        self, client_authentifie, mongo_access, suivi_documents
    ):
        """
        POST /csv/process avec des formateurs manquants doit renvoyer
        success=false avec un rapport de validation détaillé indiquant :
        - Quels formateurs sont manquants
        - Quels groupes sont affectés
        - Combien d'élèves sont affectés
        """
        # Création de l'organisme de test
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc)
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        suivi_documents.suivre_document('organismes', org_id)

        # Création d'UN SEUL formateur
        existing_formateur_email = "existing@example.com"
        formateur_doc = {
            "email": existing_formateur_email,
            "nom": "EXISTING",
            "prenom": "Existing",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": ID_ORG_TEST,
            "matricule": "TEST-XX-001",
            "created_at": datetime.now(timezone.utc),
        }
        res = mongo_access.utilisateurs_collection.insert_one(formateur_doc)
        suivi_documents.suivre_document('utilisateurs', res.inserted_id)

        # Création d'un CSV avec un MÉLANGE de formateurs existants et manquants
        missing_formateur1 = "missing.formateur1@example.com"
        missing_formateur2 = "missing.formateur2@example.com"

        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"GroupA,DUPONT,Jean,{missing_formateur1},ELEVE1,Alice,alice1@example.com\n"
            f"GroupA,DUPONT,Jean,{missing_formateur1},ELEVE2,Bob,bob1@example.com\n"
            f"GroupB,MARTIN,Marie,{missing_formateur2},ELEVE3,Charlie,charlie1@example.com\n"
            f"GroupC,EXISTING,Existing,{existing_formateur_email},ELEVE4,Diana,diana1@example.com\n"
        )

        # POST vers l'endpoint /process
        files = {"file": ("test_missing.csv", csv_content, "text/csv")}
        response = client_authentifie.post("/users/import/process", files=files)

        assert response.status_code == 200, f"Attendu 200, obtenu {response.status_code} : {response.text}"

        resp_json = response.json()
        print("\n=== APERÇU AVEC FORMATEURS MANQUANTS ===")
        print(json.dumps(resp_json, indent=2, default=str))

        # Vérifie la structure de la réponse
        assert resp_json.get("success") is False, "L'aperçu devrait échouer quand des formateurs sont manquants"
        assert resp_json.get("preview") == [], "L'aperçu devrait être vide quand la validation échoue"

        # Vérifie le rapport de validation
        validation = resp_json.get("formateurs_validation")
        assert validation is not None, "Devrait contenir un rapport formateurs_validation"
        assert validation.get("total_missing_formateurs") == 2, "Devrait signaler 2 formateurs manquants"
        assert validation.get("total_affected_groups") == 2, "Devrait signaler 2 groupes affectés (GroupA et GroupB)"
        assert validation.get("total_affected_eleves") == 3, "Devrait signaler 3 élèves affectés (2 dans GroupA, 1 dans GroupB)"

        # Vérifie la liste des formateurs manquants
        missing_list = validation.get("missing_formateurs", [])
        assert len(missing_list) == 2, "Devrait contenir 2 entrées de formateur manquant"

        # Recherche de l'entrée missing_formateur1
        missing1_entry = None
        for f in missing_list:
            if f["formateur_email"] == missing_formateur1:
                missing1_entry = f
                break
        assert missing1_entry is not None, f"Devrait avoir une entrée pour {missing_formateur1}"
        assert missing1_entry["total_eleves"] == 2, "missing_formateur1 devrait affecter 2 élèves"
        assert len(missing1_entry["affected_groups"]) == 1, "missing_formateur1 devrait affecter 1 groupe"
        assert missing1_entry["affected_groups"][0]["groupe_name"] == "GroupA"
        assert missing1_entry["affected_groups"][0]["eleve_count"] == 2
        # Nom et prénom lus dans le CSV, pour pré-remplir la création du formateur côté front
        assert missing1_entry["formateur_nom"] == "DUPONT"
        assert missing1_entry["formateur_prenom"] == "Jean"

        # Recherche de l'entrée missing_formateur2
        missing2_entry = None
        for f in missing_list:
            if f["formateur_email"] == missing_formateur2:
                missing2_entry = f
                break
        assert missing2_entry is not None, f"Devrait avoir une entrée pour {missing_formateur2}"
        assert missing2_entry["total_eleves"] == 1, "missing_formateur2 devrait affecter 1 élève"
        assert len(missing2_entry["affected_groups"]) == 1, "missing_formateur2 devrait affecter 1 groupe"
        assert missing2_entry["affected_groups"][0]["groupe_name"] == "GroupB"
        assert missing2_entry["affected_groups"][0]["eleve_count"] == 1
        assert missing2_entry["formateur_nom"] == "MARTIN"
        assert missing2_entry["formateur_prenom"] == "Marie"

        # Tentative de contournement de la validation en appelant directement /confirm avec les
        # données CSV analysées. Cela devrait toujours fonctionner comme prévu (/confirm valide
        # aussi), mais l'utilisateur a déjà été rejeté à /process, donc ce scénario ne devrait
        # pas se produire dans le flux normal.

    def test_rapport_agrege_les_groupes_de_chaque_formateur(
        self, client_authentifie, mongo_access, suivi_documents
    ):
        """
        Vérifie que le rapport de validation agrège correctement les groupes et
        les nombres d'élèves lorsqu'un même formateur enseigne dans plusieurs groupes.
        """
        # Création de l'organisme de test
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc)
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        suivi_documents.suivre_document('organismes', org_id)

        # CSV : un formateur manquant enseignant dans 3 groupes
        missing_formateur = "multi.group@example.com"
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"Group1,PROF,John,{missing_formateur},S1,First,s1@example.com\n"
            f"Group1,PROF,John,{missing_formateur},S2,Second,s2@example.com\n"
            f"Group2,PROF,John,{missing_formateur},S3,Third,s3@example.com\n"
            f"Group3,PROF,John,{missing_formateur},S4,Fourth,s4@example.com\n"
        )

        files = {"file": ("test_multi.csv", csv_content, "text/csv")}
        response = client_authentifie.post("/users/import/process", files=files)

        assert response.status_code == 200
        resp_json = response.json()

        assert resp_json.get("success") is False

        validation = resp_json.get("formateurs_validation")
        assert validation["total_missing_formateurs"] == 1
        assert validation["total_affected_groups"] == 3, "Devrait signaler 3 groupes affectés"
        assert validation["total_affected_eleves"] == 4, "Devrait signaler 4 élèves affectés"

        # Vérifie la répartition par groupe
        missing_entry = validation["missing_formateurs"][0]
        groups = missing_entry["affected_groups"]
        assert len(groups) == 3
        assert groups[0]["groupe_name"] == "Group1" and groups[0]["eleve_count"] == 2
        assert groups[1]["groupe_name"] == "Group2" and groups[1]["eleve_count"] == 1
        assert groups[2]["groupe_name"] == "Group3" and groups[2]["eleve_count"] == 1


class TestCollisionDeGroupesEntreOrganismes:
    """
    Test de non-régression pour la correction d'un bug : le filtre de requête
    de _creer_ou_mettre_a_jour_groupe() dans le service CSV.

    PROBLÈME : auparavant, _creer_ou_mettre_a_jour_groupe() filtrait uniquement par nom de groupe
    ("name"), pas par organisme ("organism_id"). Cela permettait à des
    groupes d'organismes différents d'entrer en collision pendant l'import CSV,
    écrasant silencieusement le groupe d'un organisme par les données d'un autre.

    CORRECTIF : le filtre de requête inclut désormais à la fois le nom ET l'organism_id :
         {"name": groupe, "organism_id": str(org_id)}

    Cela garantit que les noms de groupe sont uniques par organisme, et non globalement.

    TEST : vérifie que deux organismes peuvent avoir des groupes portant le même nom,
    et qu'ils restent distincts et non corrompus après des imports CSV indépendants.
    """

    def test_meme_nom_de_groupe_dans_deux_organismes_sans_collision(
        self, mongo_access, suivi_documents
    ):
        """
        TEST DE NON-RÉGRESSION : deux organismes importent des groupes portant le même nom.
        Les deux doivent créer des documents de groupe séparés, cloisonnés par organisme.
        Aucun ne doit écraser les données de l'autre.

        Scénario :
        - Création de l'Organisme A, import du CSV avec "ClassA" contenant les membres [A1, A2]
        - Création de l'Organisme B, import du CSV avec "ClassA" contenant les membres [B1, B2]
        - Vérification que le "ClassA" de l'Organisme A ne contient toujours QUE [A1, A2] (pas [B1, B2])
        - Vérification que le "ClassA" de l'Organisme B existe en tant que document séparé avec [B1, B2]
        - Vérification qu'une requête globale sur "ClassA" renvoie 2 documents ou plus des deux organismes
        """
        # ===== PRÉPARATION DE L'ORGANISME A =====
        org_a = {
            "nom": "Organization A - CrossOrgTest",
            "adresse": "1 Rue A",
            "ville": "City A",
            "code_postal": "10000",
            "contact": "admin@orga.test",
            "org_code": "ORGA_TEST",
            "created_at": datetime.now(timezone.utc)
        }
        org_a_res = mongo_access.organismes_collection.insert_one(org_a)
        org_a_id = org_a_res.inserted_id
        suivi_documents.suivre_document('organismes', org_a_id)

        # Création du formateur pour l'Organisme A
        formateur_a_email = "prof.a@crossorgtest.example"
        formateur_a = {
            "email": formateur_a_email,
            "firstName": "Prof",
            "lastName": "A",
            "organism_id": str(org_a_id),
            "roles": ["Formateur"],
            "created_at": datetime.now(timezone.utc)
        }
        formateur_a_res = mongo_access.utilisateurs_collection.insert_one(formateur_a)
        suivi_documents.suivre_document('utilisateurs', formateur_a_res.inserted_id)

        # Élèves de l'Organisme A
        student_a1_email = "studentA1@crossorgtest.example"
        student_a2_email = "studentA2@crossorgtest.example"

        student_a1 = {"email": student_a1_email, "organism_id": str(org_a_id), "roles": ["Eleve"]}
        student_a2 = {"email": student_a2_email, "organism_id": str(org_a_id), "roles": ["Eleve"]}
        student_a1_res = mongo_access.utilisateurs_collection.insert_one(student_a1)
        student_a2_res = mongo_access.utilisateurs_collection.insert_one(student_a2)
        suivi_documents.suivre_document('utilisateurs', student_a1_res.inserted_id)
        suivi_documents.suivre_document('utilisateurs', student_a2_res.inserted_id)

        # ===== PRÉPARATION DE L'ORGANISME B =====
        org_b = {
            "nom": "Organization B - CrossOrgTest",
            "adresse": "2 Rue B",
            "ville": "City B",
            "code_postal": "20000",
            "contact": "admin@orgb.test",
            "org_code": "ORGB_TEST",
            "created_at": datetime.now(timezone.utc)
        }
        org_b_res = mongo_access.organismes_collection.insert_one(org_b)
        org_b_id = org_b_res.inserted_id
        suivi_documents.suivre_document('organismes', org_b_id)

        # Création du formateur pour l'Organisme B
        formateur_b_email = "prof.b@crossorgtest.example"
        formateur_b = {
            "email": formateur_b_email,
            "firstName": "Prof",
            "lastName": "B",
            "organism_id": str(org_b_id),
            "roles": ["Formateur"],
            "created_at": datetime.now(timezone.utc)
        }
        formateur_b_res = mongo_access.utilisateurs_collection.insert_one(formateur_b)
        suivi_documents.suivre_document('utilisateurs', formateur_b_res.inserted_id)

        # Élèves de l'Organisme B
        student_b1_email = "studentB1@crossorgtest.example"
        student_b2_email = "studentB2@crossorgtest.example"

        student_b1 = {"email": student_b1_email, "organism_id": str(org_b_id), "roles": ["Eleve"]}
        student_b2 = {"email": student_b2_email, "organism_id": str(org_b_id), "roles": ["Eleve"]}
        student_b1_res = mongo_access.utilisateurs_collection.insert_one(student_b1)
        student_b2_res = mongo_access.utilisateurs_collection.insert_one(student_b2)
        suivi_documents.suivre_document('utilisateurs', student_b1_res.inserted_id)
        suivi_documents.suivre_document('utilisateurs', student_b2_res.inserted_id)

        # ===== IMPORT CSV DE L'ORGANISME A =====
        print("\n=== ORGANISME A : import CSV avec 'ClassA' ===")
        csv_a_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"ClassA,Prof,A,{formateur_a_email},StudentA,One,{student_a1_email}\n"
            f"ClassA,Prof,A,{formateur_a_email},StudentA,Two,{student_a2_email}\n"
        )

        # Appel direct du service CSV
        csv_service = CsvService()
        preview_a = csv_service.traiter_apercu("org_a_test.csv", csv_a_content.encode())
        assert preview_a.get("success") is True, f"Le traitement de l'Organisme A a échoué : {preview_a}"
        print(f" [OK] Traitement : succès, {len(preview_a.get('preview', []))} lignes obtenues")

        # Ajoute org_id aux données d'aperçu pour confirmer_import
        for row in preview_a.get("preview", []):
            row["organism_id"] = str(org_a_id)

        # Confirmation du CSV de l'Organisme A
        confirm_a = csv_service.confirmer_import(preview_a.get("preview", []))
        assert confirm_a.success is True, f"La confirmation de l'Organisme A a échoué : {confirm_a}"
        print(f" [OK] Confirmation : {confirm_a.users} élèves créés")

        # Récupération du groupe ClassA de l'Organisme A
        group_a_docs = list(mongo_access.group_db.find({
            "name": "ClassA",
            "organism_id": str(org_a_id)
        }))
        assert len(group_a_docs) == 1, f"Organisme A : 1 groupe 'ClassA' attendu, {len(group_a_docs)} trouvé(s)"
        group_a = group_a_docs[0]
        suivi_documents.suivre_document("groupe", group_a["_id"])
        group_a_member_count = len(group_a.get("membres", []))
        print(f" [OK] Groupe 'ClassA' créé avec {group_a_member_count} membres")

        # ===== IMPORT CSV DE L'ORGANISME B =====
        print("\n=== ORGANISME B : import CSV avec le même 'ClassA' ===")
        csv_b_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"ClassA,Prof,B,{formateur_b_email},StudentB,One,{student_b1_email}\n"
            f"ClassA,Prof,B,{formateur_b_email},StudentB,Two,{student_b2_email}\n"
        )

        # Traitement du CSV de l'Organisme B
        preview_b = csv_service.traiter_apercu("org_b_test.csv", csv_b_content.encode())
        assert preview_b.get("success") is True, f"Le traitement de l'Organisme B a échoué : {preview_b}"
        print(f" [OK] Traitement : succès, {len(preview_b.get('preview', []))} lignes obtenues")

        # Ajoute org_id aux données d'aperçu pour confirmer_import
        for row in preview_b.get("preview", []):
            row["organism_id"] = str(org_b_id)

        # Confirmation du CSV de l'Organisme B
        confirm_b = csv_service.confirmer_import(preview_b.get("preview", []))
        assert confirm_b.success is True, f"La confirmation de l'Organisme B a échoué : {confirm_b}"
        print(f" [OK] Confirmation : {confirm_b.users} élèves créés")

        # Récupération du groupe ClassA de l'Organisme B
        group_b_docs = list(mongo_access.group_db.find({
            "name": "ClassA",
            "organism_id": str(org_b_id)
        }))
        assert len(group_b_docs) == 1, f"Organisme B : 1 groupe 'ClassA' attendu, {len(group_b_docs)} trouvé(s)"
        group_b = group_b_docs[0]
        suivi_documents.suivre_document("groupe", group_b["_id"])
        group_b_member_count = len(group_b.get("membres", []))
        print(f" [OK] Groupe 'ClassA' créé avec {group_b_member_count} membres")

        # ===== VÉRIFICATION DE L'ABSENCE DE COLLISION =====
        print("\n=== VÉRIFICATION DE COLLISION ===")

        # 1. Le groupe de l'Organisme A doit toujours avoir ses membres D'ORIGINE (pas ceux de l'Organisme B)
        group_a_recheck = mongo_access.group_db.find_one({"_id": group_a["_id"]})
        org_a_recheck_count = len(group_a_recheck.get("membres", []))
        print(f" Membres du 'ClassA' de l'Organisme A après l'import de l'Organisme B : {org_a_recheck_count} (original : {group_a_member_count})")
        assert org_a_recheck_count == group_a_member_count, \
            f"Groupe de l'Organisme A CORROMPU : le nombre de membres est passé de {group_a_member_count} à {org_a_recheck_count}"
        print(" [OK] Le groupe de l'Organisme A n'est PAS corrompu")

        # 2. Le groupe de l'Organisme B doit avoir ses propres membres
        print(f" Membres du 'ClassA' de l'Organisme B : {group_b_member_count}")
        assert group_b_member_count > 0, "Groupe de l'Organisme B vide"
        print(" [OK] Le groupe de l'Organisme B a été créé avec succès")

        # 3. Les deux groupes doivent avoir des ObjectId DIFFÉRENTS (documents séparés)
        assert group_a["_id"] != group_b["_id"], \
            f"COLLISION : l'Organisme A et l'Organisme B partagent le MÊME _id de groupe : {group_a['_id']}"
        print(f" [OK] Les groupes ont des _id différents : {group_a['_id']} != {group_b['_id']}")

        # 4. Les deux groupes doivent avoir des organism_id DIFFÉRENTS
        assert group_a.get("organism_id") == str(org_a_id), "Le groupe de l'Organisme A a un organism_id incorrect"
        assert group_b.get("organism_id") == str(org_b_id), "Le groupe de l'Organisme B a un organism_id incorrect"
        assert group_a.get("organism_id") != group_b.get("organism_id"), \
            "COLLISION : les groupes ont le même organism_id"
        print(" [OK] Les groupes ont des organism_id différents")

        # 5. Une requête globale sur "ClassA" doit renvoyer des documents des deux organismes
        all_class_a = list(mongo_access.group_db.find({"name": "ClassA"}))
        found_orgs = set()
        for g in all_class_a:
            if g.get("name") == "ClassA":
                found_orgs.add(g.get("organism_id"))
        print(f" Recherche globale sur 'ClassA' : {len(all_class_a)} documents trouvés")
        assert str(org_a_id) in found_orgs, "Le 'ClassA' de l'Organisme A n'est pas en base"
        assert str(org_b_id) in found_orgs, "Le 'ClassA' de l'Organisme B n'est pas en base"
        print(" [OK] Les deux groupes 'ClassA' des deux organismes existent en base")

        print("\n [SUCCÈS] TEST DE NON-RÉGRESSION RÉUSSI : aucune collision inter-organismes détectée")
        print(f"   [OK] 'ClassA' de l'Organisme A : {org_a_recheck_count} membres (inchangé)")
        print(f"   [OK] 'ClassA' de l'Organisme B : {group_b_member_count} membres (séparé)")
        print("   [OK] Les deux groupes sont des documents séparés avec des périmètres d'organisme différents")
        print("   [OK] Correctif confirmé : la requête de _creer_ou_mettre_a_jour_groupe() est désormais bien cloisonnée par (name, organism_id)")


class TestGroupeCreeAlaMainReimporteParCsv:
    """
    Un groupe créé à la main n'a que le champ "name". Un import CSV portant le même
    nom (même avec une casse différente) doit mettre ce groupe à jour : pas de
    doublon et pas d'erreur renvoyée par l'index unique (organisme, name).
    """

    def test_groupe_manuel_mis_a_jour_par_csv(self, mongo_access, suivi_documents):
        org = {
            "nom": "Organisme groupe manuel",
            "adresse": "3 Rue C",
            "ville": "City C",
            "code_postal": "30000",
            "contact": "admin@orgc.test",
            "org_code": "GROUPE_MANUEL_TEST",
            "created_at": datetime.now(timezone.utc)
        }
        org_id = mongo_access.organismes_collection.insert_one(org).inserted_id
        suivi_documents.suivre_document('organismes', org_id)

        formateur_email = "prof.manuel@groupemanuel.example"
        eleve_email = "eleve.manuel@groupemanuel.example"
        formateur = {
            "email": formateur_email,
            "firstName": "Prof",
            "lastName": "Manuel",
            "organism_id": str(org_id),
            "roles": ["Formateur"],
            "created_at": datetime.now(timezone.utc)
        }
        eleve = {"email": eleve_email, "organism_id": str(org_id), "roles": ["Eleve"]}
        formateur_id = mongo_access.utilisateurs_collection.insert_one(formateur).inserted_id
        eleve_id = mongo_access.utilisateurs_collection.insert_one(eleve).inserted_id
        suivi_documents.suivre_document('utilisateurs', formateur_id)
        suivi_documents.suivre_document('utilisateurs', eleve_id)

        groupe_manuel = {
            "name": "Groupe Manuel",
            "organism_id": str(org_id),
            "membres": [],
            "created_at": datetime.now(timezone.utc)
        }
        groupe_id = mongo_access.group_db.insert_one(groupe_manuel).inserted_id
        suivi_documents.suivre_document('groupe', groupe_id)

        contenu_csv = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"groupe manuel,Prof,Manuel,{formateur_email},Eleve,Manuel,{eleve_email}\n"
        )
        csv_service = CsvService()
        apercu = csv_service.traiter_apercu("groupe_manuel.csv", contenu_csv.encode())
        assert apercu.get("success") is True, f"Le traitement a échoué : {apercu}"

        for ligne in apercu.get("preview", []):
            ligne["organism_id"] = str(org_id)
        confirmation = csv_service.confirmer_import(apercu.get("preview", []))
        assert confirmation.success is True, f"La confirmation a échoué : {confirmation}"

        groupes = list(mongo_access.group_db.find({"organism_id": str(org_id)}))
        assert len(groupes) == 1, f"1 groupe attendu dans l'organisme, {len(groupes)} trouvé(s)"
        assert groupes[0]["_id"] == groupe_id
        assert groupes[0]["name"] == "Groupe Manuel"
        assert len(groupes[0]["membres"]) == 2
