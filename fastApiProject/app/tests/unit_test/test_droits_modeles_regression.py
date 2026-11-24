"""
Tests de non-régression pour combler les lacunes de couverture des droits sur les modèles.

Deux zones de lacunes :

**LACUNE 1 : logique d'union prouvée de bout en bout via de vraies requêtes HTTP :**
- Test A : plusieurs sessions qui se chevauchent dans le même groupe avec des
  model_allocation différents prouvent que l'union fonctionne de bout en bout
  (pas seulement dans des tests unitaires simulés).
- Test B : plusieurs sessions qui se chevauchent dans des groupes différents
  prouvent que l'union inter-groupes fonctionne via de vrais endpoints.
- Test C : des sessions non chevauchantes (expirées) ne contribuent CORRECTEMENT
  PAS à l'union, prouvant que la logique de bornage temporel tient au niveau HTTP.

**LACUNE 2 : précédence budget × droits sur les modèles verrouillée explicitement :**
- Test D : budget dépassé ET droits manquants renvoie l'erreur 402 de budget (pas
  un 403 de droits). Confirme que le contrôle de budget (dépendance Security)
  s'exécute avant valider_droits_modele (à l'intérieur du corps de la fonction),
  conformément à la garantie de FastAPI.
- Test E : budget dépassé MAIS droits présents renvoie l'erreur 402 de budget,
  confirmant que le contrôle de budget bloque la requête même quand l'utilisateur
  a les droits sur le modèle (pas de court-circuit).

Tous les tests utilisent : mongo_access, suivi_documents, des emails uniques par test
(uuid4), un EdenAI simulé, et une vérification explicite du minutage des sessions.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

import pytest
from app.core.security import hacher_mot_de_passe
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.tests.conftest import ID_ORG_TEST
from starlette import status

# ============================================================================
# FIXTURE : organisme dont le plafond de budget est atteint (registre de consommation)
# ============================================================================

@pytest.fixture
def organisme_au_plafond(mongo_access):
    """Met l'organisme de test au plafond : plafond de 10 EUR, taux 1:1, sans marge, et 11 USD consommés.

    Les réglages existants sont sauvegardés puis restaurés ; les lignes de registre écrites sont supprimées.
    """
    reglages = mongo_access.reglages_collection
    registre = mongo_access.consommation_collection
    ids_reglages = ["global", f"organisme:{ID_ORG_TEST}"]
    sauvegarde = list(reglages.find({"_id": {"$in": ids_reglages}}))
    reglages.delete_many({"_id": {"$in": ids_reglages}})
    reglages.insert_one({"_id": "global", "taux_usd_eur_micros": 1_000_000, "marge_bp": 0})
    reglages.insert_one({"_id": f"organisme:{ID_ORG_TEST}", "plafond_organisme_centimes": 1_000})

    identifiant_ligne = uuid4().hex
    maintenant = datetime.now(timezone.utc)
    ligne = LigneConsommation(
        organism_id=str(ID_ORG_TEST),
        user_email="plafond.atteint@test.com",
        type=TypeConsommation.TEXT,
        modelused="gpt-4o-mini",
        statut=StatutConsommation.FINALISEE,
        cout_statut=StatutCout.FOURNI,
        cost_usd_micros=11_000_000,
        request_id=identifiant_ligne,
        created_at=maintenant,
        finalisee_at=maintenant,
    )
    registre.insert_one(ligne.model_dump())

    yield

    registre.delete_many({"request_id": identifiant_ligne})
    reglages.delete_many({"_id": {"$in": ids_reglages}})
    if sauvegarde:
        reglages.insert_many(sauvegarde)

# ============================================================================
# TESTS LACUNE 1 : logique d'union de bout en bout via de vraies requêtes HTTP
# ============================================================================

class TestUnionDesDroitsDeBoutEnBout:
    """Prouve que le comportement d'union de resoudre_droits_modeles fonctionne via de vrais endpoints HTTP."""

    def test_union_de_sessions_chevauchantes_du_meme_groupe(self, client, mongo_access, suivi_documents):
        """
        Formé dans 1 groupe avec 2 sessions qui se chevauchent, accordant des modèles différents.
        - Session 1 : accorde ["gpt-4o-mini"]
        - Session 2 : accorde ["dall-e-3"]
        Vérifie : l'union fonctionne, les deux modèles réussissent, un troisième est bloqué.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.union.same.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Création de l'utilisateur Formé
        utilisateur_forme = {
            "email": unique_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "UnionSame",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-UNION-SAME-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.utilisateurs_collection.insert_one(utilisateur_forme)
        user_id = user_result.inserted_id
        suivi_documents.suivre_document("utilisateurs", user_id)

        # 2. Création d'un groupe
        group_doc = {
            "name": "Test Group Union Same",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.groupe_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        suivi_documents.suivre_document("groupe", group_id)

        # 3. Création de 2 sessions qui se chevauchent dans le même groupe, avec des model_allocation différents
        session_1_doc = {
            "name": "Session 1 - Text Models",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_1_result = mongo_access.sessions_collection.insert_one(session_1_doc)
        suivi_documents.suivre_document("sessions", session_1_result.inserted_id)

        session_2_doc = {
            "name": "Session 2 - Image Models",
            "start_time": now - timedelta(hours=1),  # Chevauche la session 1
            "end_time": now + timedelta(hours=1),   # Chevauche la session 1
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["dall-e-3"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_2_result = mongo_access.sessions_collection.insert_one(session_2_doc)
        suivi_documents.suivre_document("sessions", session_2_result.inserted_id)

        # 4. Connexion
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique') as faux_appel:
            faux_appel.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # 5. Vérifie : le modèle de la Session 1 réussit
            resp_1 = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_1.status_code in [200, 201], \
                f"Le modèle de la session 1 devrait réussir, obtenu {resp_1.status_code} : {resp_1.json()}"

            # 6. Vérifie : le modèle de la Session 2 réussit (prouve l'UNION, pas "dernière session seulement")
            # Génération d'image via /images/generate-image/ avec un corps JSON
            with patch('app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique') as mock_call_2:
                mock_call_2.return_value = {"image_url": "https://example.com/mock_image.png", "cost": 0.05}

                resp_2 = client.post(
                    "/images/generate-image/",
                    json={"prompt": "Test image prompt", "model_id": "dall-e-3"},
                    headers={"Authorization": f"Bearer {token}"}
                )
                assert resp_2.status_code in [200, 201], \
                    f"Le modèle de la session 2 devrait réussir (union), obtenu {resp_2.status_code} : {resp_2.json()}"

            # 7. Vérifie : un modèle absent des DEUX allocations est bloqué (403)
            resp_denied = client.post(
                "/prompts/create_prompt/mistral-small",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_denied.status_code == status.HTTP_403_FORBIDDEN, \
                f"Un modèle absent des deux allocations devrait être bloqué, obtenu {resp_denied.status_code} : {resp_denied.json()}"
            assert "Vous n'avez pas accès" in resp_denied.json()["detail"]

    def test_union_entre_plusieurs_groupes(self, client, mongo_access, suivi_documents):
        """
        Le Formé est membre de 2 groupes différents, chacun avec une session active
        accordant un modèle différent. Prouve que l'union inter-groupes fonctionne
        de bout en bout.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.union.multi.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Création de l'utilisateur Formé
        utilisateur_forme = {
            "email": unique_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "UnionMulti",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-UNION-MULTI-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.utilisateurs_collection.insert_one(utilisateur_forme)
        user_id = user_result.inserted_id
        suivi_documents.suivre_document("utilisateurs", user_id)

        # 2. Création de 2 groupes (l'utilisateur membre des deux)
        group_1_doc = {
            "name": "Test Group Multi 1",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_1_result = mongo_access.groupe_collection.insert_one(group_1_doc)
        group_1_id = group_1_result.inserted_id
        suivi_documents.suivre_document("groupe", group_1_id)

        group_2_doc = {
            "name": "Test Group Multi 2",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_2_result = mongo_access.groupe_collection.insert_one(group_2_doc)
        group_2_id = group_2_result.inserted_id
        suivi_documents.suivre_document("groupe", group_2_id)

        # 3. Création de 2 sessions (une par groupe) avec des model_allocation différents
        session_1_doc = {
            "name": "Session Group 1 - Text",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_1_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_1_result = mongo_access.sessions_collection.insert_one(session_1_doc)
        suivi_documents.suivre_document("sessions", session_1_result.inserted_id)

        session_2_doc = {
            "name": "Session Group 2 - Image",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_2_id,
            "organization_id": org_id,
            "model_allocation": ["dall-e-3"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_2_result = mongo_access.sessions_collection.insert_one(session_2_doc)
        suivi_documents.suivre_document("sessions", session_2_result.inserted_id)

        # 4. Connexion
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique') as faux_appel:
            faux_appel.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # 5. Le modèle de la session du Groupe 1 réussit
            resp_1 = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_1.status_code in [200, 201], \
                f"Le modèle de la session du groupe 1 devrait réussir, obtenu {resp_1.status_code}"

            # 6. Le modèle de la session du Groupe 2 réussit (prouve l'union INTER-GROUPES)
            with patch('app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique') as mock_call_2:
                mock_call_2.return_value = {"image_url": "https://example.com/mock_image.png", "cost": 0.05}

                resp_2 = client.post(
                    "/images/generate-image/",
                    json={"prompt": "Test image prompt", "model_id": "dall-e-3"},
                    headers={"Authorization": f"Bearer {token}"}
                )
                assert resp_2.status_code in [200, 201], \
                    f"Le modèle de la session du groupe 2 devrait réussir (union inter-groupes), obtenu {resp_2.status_code}"

            # 7. Le modèle absent des deux allocations est bloqué
            resp_denied = client.post(
                "/prompts/create_prompt/mistral-small",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_denied.status_code == status.HTTP_403_FORBIDDEN

    def test_sessions_sans_chevauchement_ne_s_additionnent_pas(self, client, mongo_access, suivi_documents):
        """
        Formé dans 1 groupe avec 2 sessions :
        - Session 1 : actuellement active, accorde ["gpt-4o-mini"]
        - Session 2 : déjà expirée (terminée dans le passé), accorde ["dall-e-3"]

        Vérifie : le modèle de la Session 1 réussit, celui de la Session 2 est
        bloqué (une session expirée ne participe pas à l'union). Prouve que la
        logique de bornage temporel des tests unitaires du résolveur tient au
        niveau HTTP.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.nonoverlap.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Création de l'utilisateur Formé
        utilisateur_forme = {
            "email": unique_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "NoOverlap",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-NONOVERLAP-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.utilisateurs_collection.insert_one(utilisateur_forme)
        user_id = user_result.inserted_id
        suivi_documents.suivre_document("utilisateurs", user_id)

        # 2. Création d'un groupe
        group_doc = {
            "name": "Test Group NoOverlap",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.groupe_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        suivi_documents.suivre_document("groupe", group_id)

        # 3. Création de 2 sessions avec des fenêtres temporelles différentes
        # Session 1 : actuellement active
        session_1_doc = {
            "name": "Session 1 - Active Now",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_1_result = mongo_access.sessions_collection.insert_one(session_1_doc)
        suivi_documents.suivre_document("sessions", session_1_result.inserted_id)

        # Session 2 : déjà expirée (terminée dans le passé)
        session_2_doc = {
            "name": "Session 2 - Expired Past",
            "start_time": now - timedelta(hours=4),
            "end_time": now - timedelta(hours=1),  # Terminée il y a 1 heure : définitivement expirée
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["dall-e-3"],
            "status": "Terminée",
            "is_active": False,
            "created_at": datetime.now(timezone.utc)
        }
        session_2_result = mongo_access.sessions_collection.insert_one(session_2_doc)
        suivi_documents.suivre_document("sessions", session_2_result.inserted_id)

        # 4. Connexion
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique') as faux_appel:
            faux_appel.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # 5. Le modèle de la session active réussit
            resp_active = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_active.status_code in [200, 201], \
                f"Le modèle de la session active devrait réussir, obtenu {resp_active.status_code}"

            # 6. Le modèle de la session expirée est bloqué (PAS dans l'union)
            resp_expired = client.post(
                "/images/generate-image/",
                json={"prompt": "Test image prompt", "model_id": "dall-e-3"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_expired.status_code == status.HTTP_403_FORBIDDEN, \
                f"Le modèle de la session expirée devrait être bloqué (absent de l'union), obtenu {resp_expired.status_code}"
            assert "Vous n'avez pas accès" in resp_expired.json()["detail"]


# ============================================================================
# TESTS LACUNE 2 : précédence budget × droits sur les modèles
# ============================================================================

class TestPrioriteDuBudgetSurLesDroits:
    """Verrouille le comportement et la précédence de l'interaction budget × droits."""

    def test_budget_depasse_et_droits_absents_renvoie_l_erreur_de_budget_pas_celle_de_droits(
        self, client, mongo_access, suivi_documents, organisme_au_plafond
    ):
        """
        Utilisateur dont l'organisme a atteint son plafond de budget ET dépourvu de droits sur le modèle.
        Demande un modèle pour lequel il n'a NI budget NI droits.
        Vérifie : erreur 402 de budget (pas une erreur 403 de droits).
        Confirme que le contrôle de budget (dépendance Security) s'exécute avant
        valider_droits_modele (appelée à l'intérieur du corps de la fonction). Les
        dépendances FastAPI Security() s'exécutent toujours avant le corps de la
        fonction de route.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.budget.first.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Création de l'utilisateur Formé
        utilisateur_forme = {
            "email": unique_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "BudgetFirst",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-BUDGET-FIRST-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.utilisateurs_collection.insert_one(utilisateur_forme)
        user_id = user_result.inserted_id
        suivi_documents.suivre_document("utilisateurs", user_id)

        # 2. Création d'un groupe avec cet utilisateur comme membre
        group_doc = {
            "name": "Test Group Budget First",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.groupe_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        suivi_documents.suivre_document("groupe", group_id)

        # 3. Création d'une session n'accordant QUE le modèle A (pas le modèle B)
        session_doc = {
            "name": "Session Model A Only",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],  # Modèle A uniquement
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        suivi_documents.suivre_document("sessions", session_result.inserted_id)

        # 4. Le budget de l'organisme est atteint (fixture organisme_au_plafond : 11 USD pour un plafond de 10 EUR)

        # 5. Connexion
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        # 6. Demande le modèle B (hors allocation, hors budget)
        # Le contrôle de budget (dépendance Security) se déclenche AVANT valider_droits_modele
        # (à l'intérieur du corps de la fonction), donc doit renvoyer 402, pas 403
        response = client.post(
            "/prompts/create_prompt/mistral-small",  # Modèle B (hors allocation)
            params={"page": "test"},
            data={"user_prompt": "Test prompt"},
            headers={"Authorization": f"Bearer {token}"}
        )

        # 7. Vérifie 402 (budget), car le contrôle de budget s'exécute en premier en tant que dépendance Security
        assert response.status_code == status.HTTP_402_PAYMENT_REQUIRED, \
            f"Attendu 402 (erreur de budget), obtenu {response.status_code} : {response.json()}"
        detail = response.json()["detail"]
        assert "Monthly budget exceeded" in detail or "budget" in detail.lower(), \
            f"Message d'erreur de budget attendu, obtenu : {detail}"

    def test_budget_depasse_avec_droits_renvoie_l_erreur_de_budget(
        self, client, mongo_access, suivi_documents, organisme_au_plafond
    ):
        """
        Utilisateur dont l'organisme a atteint son plafond de budget mais AYANT les droits sur le modèle.
        Demande un modèle pour lequel il a bien les droits (mais dont le budget est dépassé).
        Vérifie : erreur 402 de budget (pas court-circuitée par le contrôle des droits).
        Confirme que les droits ne contournent pas accidentellement TOUS les chemins d'erreur.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.budget.second.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Création de l'utilisateur Formé
        utilisateur_forme = {
            "email": unique_email,
            "hashed_password": hacher_mot_de_passe("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "BudgetSecond",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-BUDGET-SECOND-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.utilisateurs_collection.insert_one(utilisateur_forme)
        user_id = user_result.inserted_id
        suivi_documents.suivre_document("utilisateurs", user_id)

        # 2. Création d'un groupe
        group_doc = {
            "name": "Test Group Budget Second",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.groupe_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        suivi_documents.suivre_document("groupe", group_id)

        # 3. Création d'une session accordant le modèle A
        session_doc = {
            "name": "Session Model A",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],  # Modèle A (les droits seront présents)
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        suivi_documents.suivre_document("sessions", session_result.inserted_id)

        # 4. Le budget de l'organisme est atteint (fixture organisme_au_plafond : 11 USD pour un plafond de 10 EUR)

        # 5. Connexion
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Échec de la connexion : {login_resp.json()}"
        token = login_resp.json()["access_token"]

        # 6. Demande le modèle A (droits présents, mais pas de budget)
        # Devrait échouer avec un 402 (erreur de budget)
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini",  # Modèle A (droits présents, budget dépassé)
            params={"page": "test"},
            data={"user_prompt": "Test prompt"},
            headers={"Authorization": f"Bearer {token}"}
        )

        # 7. Vérifie 402 (budget), confirmant que le contrôle des droits n'a pas court-circuité
        assert response.status_code == 402, \
            f"Attendu 402 (erreur de budget), obtenu {response.status_code} : {response.json()}"
        detail = response.json()["detail"]
        assert "Monthly budget exceeded" in detail or "budget" in detail.lower(), \
            f"Message d'erreur de budget attendu, obtenu : {detail}"
