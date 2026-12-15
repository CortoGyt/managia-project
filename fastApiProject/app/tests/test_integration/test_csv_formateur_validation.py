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

        # Vérifie la structure de la réponse
        assert resp_json.get("success") is True, "L'aperçu devrait réussir avec des formateurs valides"
        assert isinstance(resp_json.get("preview"), list), "Devrait contenir des données d'aperçu"
        # Une ligne « formateur » par groupe, puis une ligne par élève : 2 groupes d'un élève chacun
        assert len(resp_json["preview"]) == 4, resp_json["preview"]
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

    def test_rapport_agrege_les_groupes_de_chaque_formateur(self, client_authentifie):
        """
        Vérifie que le rapport de validation agrège correctement les groupes et
        les nombres d'élèves lorsqu'un même formateur enseigne dans plusieurs groupes.
        """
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
        assert groups[0]["groupe_name"] == "Group1"
        assert groups[0]["eleve_count"] == 2
        assert groups[1]["groupe_name"] == "Group2"
        assert groups[1]["eleve_count"] == 1
        assert groups[2]["groupe_name"] == "Group3"
        assert groups[2]["eleve_count"] == 1


class TestCollisionDeGroupesEntreOrganismes:
    """
    Deux organismes peuvent avoir un groupe du même nom : l'import CSV de l'un ne touche pas
    au groupe de l'autre.
    """

    def test_meme_nom_de_groupe_dans_deux_organismes_sans_collision(
        self, mongo_access, suivi_documents
    ):
        """
        L'organisme A puis l'organisme B importent chacun un groupe « ClassA » (formateur + 2 élèves) :
        deux groupes distincts, et celui de A garde ses membres après l'import de B.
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
        csv_a_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"ClassA,Prof,A,{formateur_a_email},StudentA,One,{student_a1_email}\n"
            f"ClassA,Prof,A,{formateur_a_email},StudentA,Two,{student_a2_email}\n"
        )

        # Appel direct du service CSV
        csv_service = CsvService()
        preview_a = csv_service.traiter_apercu("org_a_test.csv", csv_a_content.encode())
        assert preview_a.get("success") is True, f"Le traitement de l'Organisme A a échoué : {preview_a}"

        # Ajoute org_id aux données d'aperçu pour confirmer_import
        for row in preview_a.get("preview", []):
            row["organism_id"] = str(org_a_id)

        # Confirmation du CSV de l'Organisme A
        confirm_a = csv_service.confirmer_import(preview_a.get("preview", []))
        assert confirm_a.success is True, f"La confirmation de l'Organisme A a échoué : {confirm_a}"

        # Récupération du groupe ClassA de l'Organisme A
        group_a_docs = list(mongo_access.group_db.find({
            "name": "ClassA",
            "organism_id": str(org_a_id)
        }))
        assert len(group_a_docs) == 1, f"Organisme A : 1 groupe 'ClassA' attendu, {len(group_a_docs)} trouvé(s)"
        group_a = group_a_docs[0]
        suivi_documents.suivre_document("groupe", group_a["_id"])
        assert len(group_a["membres"]) == 3

        # ===== IMPORT CSV DE L'ORGANISME B =====
        csv_b_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"ClassA,Prof,B,{formateur_b_email},StudentB,One,{student_b1_email}\n"
            f"ClassA,Prof,B,{formateur_b_email},StudentB,Two,{student_b2_email}\n"
        )

        # Traitement du CSV de l'Organisme B
        preview_b = csv_service.traiter_apercu("org_b_test.csv", csv_b_content.encode())
        assert preview_b.get("success") is True, f"Le traitement de l'Organisme B a échoué : {preview_b}"

        # Ajoute org_id aux données d'aperçu pour confirmer_import
        for row in preview_b.get("preview", []):
            row["organism_id"] = str(org_b_id)

        # Confirmation du CSV de l'Organisme B
        confirm_b = csv_service.confirmer_import(preview_b.get("preview", []))
        assert confirm_b.success is True, f"La confirmation de l'Organisme B a échoué : {confirm_b}"

        # Récupération du groupe ClassA de l'Organisme B
        group_b_docs = list(mongo_access.group_db.find({
            "name": "ClassA",
            "organism_id": str(org_b_id)
        }))
        assert len(group_b_docs) == 1, f"Organisme B : 1 groupe 'ClassA' attendu, {len(group_b_docs)} trouvé(s)"
        group_b = group_b_docs[0]
        suivi_documents.suivre_document("groupe", group_b["_id"])
        assert len(group_b["membres"]) == 3

        # ===== VÉRIFICATION DE L'ABSENCE DE COLLISION =====
        assert group_a["_id"] != group_b["_id"]
        group_a_relu = mongo_access.group_db.find_one({"_id": group_a["_id"]})
        assert group_a_relu["organism_id"] == str(org_a_id)
        assert group_a_relu["membres"] == group_a["membres"]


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
