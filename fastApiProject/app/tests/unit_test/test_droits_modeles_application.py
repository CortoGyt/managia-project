"""
Application des droits sur les modèles : valider_droits_modele() et les routes de génération.

Un Formé n'utilise que les modèles de ses sessions en cours (union de toutes ses sessions, tous groupes
confondus). Le refus a lieu avant tout appel au fournisseur. Admin et SuperAdmin ne sont pas concernés.
Le contrôle de budget passe avant celui des droits.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

import pytest
from app.api.dependencies import valider_droits_modele
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.models.users_model import UserDisplay
from app.tests.conftest import ID_ORG_TEST
from fastapi import HTTPException

MOT_DE_PASSE = "TestPassword123!"  # pragma: allowlist secret
FOURNISSEUR = "app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique"
REPONSE_TEXTE = {"generated_text": "Réponse simulée", "cost": 0.01}
REPONSE_IMAGE = {"image_url": "https://example.com/image.png", "cost": 0.05}
UNE_HEURE = timedelta(hours=1)
REFUS = "Vous n'avez pas accès à ce modèle dans votre session actuelle. Modèles disponibles: "


def _envoyer_prompt(client, entetes, model_id):
    return client.post(
        f"/prompts/create_prompt/{model_id}",
        params={"page": "test"},
        data={"user_prompt": "Question de test"},
        headers=entetes,
    )


def _generer_image(client, entetes, model_id):
    return client.post(
        "/images/generate-image/",
        json={"prompt": "Image de test", "model_id": model_id},
        headers=entetes,
    )


@pytest.fixture
def connecter(client, fabrique_utilisateur_en_base):
    """Crée un utilisateur de l'organisme de test avec les rôles donnés et renvoie ses en-têtes de connexion."""
    def _connecter(roles):
        utilisateur = fabrique_utilisateur_en_base(roles=roles, password=MOT_DE_PASSE, organism_id=ID_ORG_TEST)
        reponse = client.post("/auth/token", data={"username": utilisateur["email"], "password": MOT_DE_PASSE})
        assert reponse.status_code == 200, reponse.text
        entetes = {"Authorization": f"Bearer {reponse.json()['access_token']}"}
        return utilisateur, entetes
    return _connecter


@pytest.fixture
def forme_connecte(connecter, fabrique_groupe_en_base, fabrique_session_en_base):
    """Crée un Formé, ses groupes et ses sessions, puis renvoie ses en-têtes de connexion.

    Chaque session est un tuple (numéro de groupe, modèles alloués, début, fin), le début et la fin
    étant des décalages par rapport à maintenant. Le Formé est membre de chaque groupe cité.
    """
    def _creer(sessions):
        utilisateur, entetes = connecter(["Formé"])
        maintenant = datetime.now(timezone.utc)
        groupes = {}
        for numero_groupe, modeles, debut, fin in sessions:
            if numero_groupe not in groupes:
                groupes[numero_groupe] = fabrique_groupe_en_base(membres=[str(utilisateur["_id"])])
            fabrique_session_en_base(
                group_id=groupes[numero_groupe]["_id"],
                model_allocation=modeles,
                start_time=maintenant + debut,
                end_time=maintenant + fin,
            )
        return entetes
    return _creer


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


class TestValidationDesDroitsSurLesModeles:
    """valider_droits_modele() seule, avec le résolveur simulé."""

    @pytest.mark.asyncio
    async def test_admin_contourne_le_controle_sans_resoudre_les_droits(self):
        utilisateur = UserDisplay(id="user123", email="admin@test.com", roles=["Admin"], organism_id="org123")
        with patch("app.api.dependencies.resoudre_droits_modeles") as faux_resolveur:
            faux_resolveur.return_value = set()
            assert await valider_droits_modele(utilisateur, "gpt-4o-mini") is None
            faux_resolveur.assert_not_called()

    @pytest.mark.asyncio
    async def test_formateur_passe_si_le_modele_est_dans_ses_droits(self):
        utilisateur = UserDisplay(id="user789", email="formateur@test.com", roles=["Formateur"], organism_id="org123")
        with patch("app.api.dependencies.resoudre_droits_modeles") as faux_resolveur:
            faux_resolveur.return_value = {"dall-e-3", "stable-diffusion-3"}
            assert await valider_droits_modele(utilisateur, "dall-e-3") is None
            faux_resolveur.assert_called_once()

    @pytest.mark.asyncio
    async def test_formateur_refuse_si_le_modele_n_est_pas_dans_ses_droits(self):
        utilisateur = UserDisplay(id="user789", email="formateur@test.com", roles=["Formateur"], organism_id="org123")
        with patch("app.api.dependencies.resoudre_droits_modeles") as faux_resolveur:
            faux_resolveur.return_value = set()
            with pytest.raises(HTTPException) as erreur:
                await valider_droits_modele(utilisateur, "dall-e-3")
        assert erreur.value.status_code == 403
        assert erreur.value.detail == REFUS + "aucun"


class TestDroitsSurLaCreationDePrompt:
    """POST /prompts/create_prompt/{model_id}."""

    def test_modele_hors_session_refuse_sans_appeler_le_fournisseur(self, client, forme_connecte):
        entetes = forme_connecte([(1, ["gpt-4o-mini"], -UNE_HEURE, UNE_HEURE)])
        with patch(FOURNISSEUR) as faux_fournisseur:
            faux_fournisseur.return_value = REPONSE_TEXTE
            reponse = _envoyer_prompt(client, entetes, "mistral-small")
        assert reponse.status_code == 403, reponse.text
        assert reponse.json()["detail"] == REFUS + "gpt-4o-mini"
        faux_fournisseur.assert_not_called()

    def test_modele_de_la_session_appelle_le_fournisseur(self, client, forme_connecte):
        entetes = forme_connecte([(1, ["gpt-4o-mini"], -UNE_HEURE, UNE_HEURE)])
        with patch(FOURNISSEUR) as faux_fournisseur:
            faux_fournisseur.return_value = REPONSE_TEXTE
            reponse = _envoyer_prompt(client, entetes, "gpt-4o-mini")
        assert reponse.status_code == 201, reponse.text
        faux_fournisseur.assert_called()

    def test_superadmin_sans_session_n_est_pas_bloque(self, client, connecter):
        _, entetes = connecter(["SuperAdmin"])
        with patch(FOURNISSEUR) as faux_fournisseur:
            faux_fournisseur.return_value = REPONSE_TEXTE
            reponse = _envoyer_prompt(client, entetes, "gpt-4o-mini")
        assert reponse.status_code == 201, reponse.text
        faux_fournisseur.assert_called()


@pytest.mark.parametrize(
    "modele_alloue",
    ["mistral-small", "gpt-4o-mini"],
    ids=["premier_modele_refuse", "second_modele_refuse"],
)
def test_comparaison_refusee_si_l_un_des_deux_modeles_est_hors_session(client, forme_connecte, modele_alloue):
    """La comparaison porte sur gpt-4o-mini puis mistral-small ; la session n'en alloue qu'un seul."""
    entetes = forme_connecte([(1, [modele_alloue], -UNE_HEURE, UNE_HEURE)])
    with patch(FOURNISSEUR) as faux_fournisseur:
        faux_fournisseur.return_value = REPONSE_TEXTE
        reponse = client.post(
            "/prompts/compare",
            params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test"},
            data={"user_prompt": "Question de test"},
            headers=entetes,
        )
    assert reponse.status_code == 403, reponse.text
    assert reponse.json()["detail"] == REFUS + modele_alloue
    faux_fournisseur.assert_not_called()


class TestUnionDesDroitsParLesRoutes:
    """Les droits sont l'union des sessions en cours, prouvée par les vraies routes."""

    def _verifier_union(self, client, entetes):
        with patch(FOURNISSEUR) as faux_fournisseur:
            faux_fournisseur.return_value = REPONSE_TEXTE
            reponse_texte = _envoyer_prompt(client, entetes, "gpt-4o-mini")
            faux_fournisseur.return_value = REPONSE_IMAGE
            reponse_image = _generer_image(client, entetes, "dall-e-3")
            reponse_refusee = _envoyer_prompt(client, entetes, "mistral-small")
        assert reponse_texte.status_code == 201, reponse_texte.text
        assert reponse_image.status_code == 200, reponse_image.text
        assert reponse_refusee.status_code == 403, reponse_refusee.text
        assert reponse_refusee.json()["detail"] == REFUS + "dall-e-3, gpt-4o-mini"

    def test_union_de_deux_sessions_du_meme_groupe(self, client, forme_connecte):
        entetes = forme_connecte([
            (1, ["gpt-4o-mini"], -2 * UNE_HEURE, 2 * UNE_HEURE),
            (1, ["dall-e-3"], -UNE_HEURE, UNE_HEURE),
        ])
        self._verifier_union(client, entetes)

    def test_union_de_deux_groupes(self, client, forme_connecte):
        entetes = forme_connecte([
            (1, ["gpt-4o-mini"], -2 * UNE_HEURE, 2 * UNE_HEURE),
            (2, ["dall-e-3"], -UNE_HEURE, UNE_HEURE),
        ])
        self._verifier_union(client, entetes)

    def test_une_session_terminee_ne_donne_plus_de_droits(self, client, forme_connecte):
        entetes = forme_connecte([
            (1, ["gpt-4o-mini"], -2 * UNE_HEURE, 2 * UNE_HEURE),
            (1, ["dall-e-3"], -4 * UNE_HEURE, -UNE_HEURE),
        ])
        with patch(FOURNISSEUR) as faux_fournisseur:
            faux_fournisseur.return_value = REPONSE_TEXTE
            reponse_texte = _envoyer_prompt(client, entetes, "gpt-4o-mini")
            reponse_image = _generer_image(client, entetes, "dall-e-3")
        assert reponse_texte.status_code == 201, reponse_texte.text
        assert reponse_image.status_code == 403, reponse_image.text
        assert reponse_image.json()["detail"] == REFUS + "gpt-4o-mini"


def test_budget_depasse_passe_avant_l_absence_de_droits(client, forme_connecte, organisme_au_plafond):
    """Budget atteint et modèle hors session : le contrôle de budget (dépendance de la route) répond en premier."""
    entetes = forme_connecte([(1, ["gpt-4o-mini"], -UNE_HEURE, UNE_HEURE)])
    reponse = _envoyer_prompt(client, entetes, "mistral-small")
    assert reponse.status_code == 402, reponse.text
    assert reponse.json()["detail"].startswith("Budget mensuel dépassé.")
