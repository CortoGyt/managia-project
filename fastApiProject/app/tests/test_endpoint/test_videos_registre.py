"""Tests d'intégration des vidéos dans le registre de consommation : réservation à la soumission, règlement par la
tâche de fond, et rattrapage des réservations restées ouvertes.

EdenAI est simulé. Les lignes de registre de ces tests ont un identifiant public préfixé « video-test- » : elles sont
supprimées avant et après chaque test, ainsi que les réglages de l'organisme de test (sauvegardés puis restaurés).
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from app.api.endpoints.video import video_service
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId

ORG = str(ID_ORG_TEST)
EMAIL_ADMIN = "test.admin@test.com"
MODELE = "amazon-nova-reel-1-0"
FILTRE_LIGNES = {"request_id": {"$regex": "^video:video-test-"}}
IDS_REGLAGES = ["global", f"organisme:{ID_ORG_TEST}"]


@pytest.fixture(autouse=True)
def etat_propre(mongo_access):
    registre = mongo_access.consommation_collection
    reglages = mongo_access.reglages_collection
    sauvegarde = list(reglages.find({"_id": {"$in": IDS_REGLAGES}}))
    registre.delete_many(FILTRE_LIGNES)
    yield
    registre.delete_many(FILTRE_LIGNES)
    reglages.delete_many({"_id": {"$in": IDS_REGLAGES}})
    if sauvegarde:
        reglages.insert_many(sauvegarde)


class Fournisseur:
    """Simule la soumission et le suivi d'une vidéo chez EdenAI."""

    def __init__(self, monkeypatch):
        self.public_id = f"video-test-{uuid.uuid4().hex[:12]}"
        self.cout_annonce = 0.0
        self.attente = ("https://example.com/demo.mp4", 0.10)

        class ModeleFactice:
            model = MODELE
            provider = "amazon"

        async def soumettre(*args, **kwargs):
            return {"public_id": self.public_id, "cost": self.cout_annonce}

        async def attendre(*args, **kwargs):
            if isinstance(self.attente, Exception):
                raise self.attente
            return self.attente

        async def creer_modele_de_test(factory, model_id):
            return ModeleFactice()

        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.appeler_modele_via_fabrique", soumettre
        )
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.attendre_video", attendre
        )
        monkeypatch.setattr(
            "app.factory.domain.factory.ai_model_factory.AIModelFactory.create",
            creer_modele_de_test,
        )

    @property
    def cle(self):
        return f"video:{self.public_id}"


@pytest.fixture
def fournisseur(monkeypatch):
    return Fournisseur(monkeypatch)


def generer(client, headers, suivi_documents):
    reponse = client.post(
        "/videos/generate-video/",
        json={"prompt": "Un chat qui danse", "model_id": MODELE},
        headers=headers,
    )
    assert reponse.status_code in [200, 201], reponse.text
    video_id = reponse.json().get("id") or reponse.json().get("_id")
    suivi_documents.suivre_document("video", video_id)
    return video_id


def ligne_du_registre(mongo_access, cle):
    return mongo_access.consommation_collection.find_one({"request_id": cle})


class TestReglementParLaTacheDeFond:
    def test_video_terminee_ecrit_une_ligne_finalisee_au_cout_reel(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        video_id = generer(client, entetes_admin, suivi_documents)

        ligne = ligne_du_registre(mongo_access, fournisseur.cle)
        assert ligne is not None
        assert ligne["type"] == "video"
        assert ligne["statut"] == "finalisee"
        assert ligne["cout_statut"] == "fourni"
        assert ligne["cost_usd_micros"] == 100_000
        assert ligne["organism_id"] == ORG
        assert ligne["user_email"] == EMAIL_ADMIN
        assert ligne["modelused"] == MODELE
        assert (ligne["ref_collection"], ligne["ref_id"]) == ("video_db", video_id)
        assert ligne["finalisee_at"] is not None

    def test_video_en_echec_libere_la_reservation(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        fournisseur.attente = (None, 0.0)
        generer(client, entetes_admin, suivi_documents)

        ligne = ligne_du_registre(mongo_access, fournisseur.cle)
        assert ligne["statut"] == "liberee"
        assert ligne["liberee_at"] is not None
        assert ligne["cost_usd_micros"] is None

    def test_cout_reel_absent_est_signale_manquant(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        fournisseur.attente = ("https://example.com/demo.mp4", 0.0)
        generer(client, entetes_admin, suivi_documents)

        ligne = ligne_du_registre(mongo_access, fournisseur.cle)
        assert ligne["statut"] == "finalisee"
        assert ligne["cout_statut"] == "manquant"
        assert ligne["cost_usd_micros"] is None

    def test_delai_depasse_laisse_la_reservation_ouverte_avec_l_estimation_par_defaut(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        fournisseur.attente = TimeoutError("30 minutes")
        generer(client, entetes_admin, suivi_documents)

        ligne = ligne_du_registre(mongo_access, fournisseur.cle)
        assert ligne["statut"] == "reservee"
        assert ligne["cout_statut"] == "estime"
        assert ligne["reserved_usd_micros"] == 1_000_000

    def test_le_cout_annonce_a_la_soumission_sert_d_estimation(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        fournisseur.cout_annonce = 0.48
        fournisseur.attente = TimeoutError("30 minutes")
        generer(client, entetes_admin, suivi_documents)

        assert (
            ligne_du_registre(mongo_access, fournisseur.cle)["reserved_usd_micros"]
            == 480_000
        )

    def test_la_ligne_survit_a_la_suppression_de_la_video(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        video_id = generer(client, entetes_admin, suivi_documents)

        suppression = client.delete(
            f"/videos/delete-video/{video_id}", headers=entetes_admin
        )

        assert suppression.status_code == 200, suppression.text
        assert (
            ligne_du_registre(mongo_access, fournisseur.cle)["cost_usd_micros"]
            == 100_000
        )


class TestLaReservationCompteDansLePlafond:
    def test_une_video_en_cours_bloque_les_appels_suivants_quand_le_plafond_est_atteint(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur
    ):
        # Plafond de l'organisme : 0,50 EUR, taux 1:1. La vidéo réserve 1 USD, donc le plafond est franchi.
        mongo_access.reglages_collection.delete_many({"_id": {"$in": IDS_REGLAGES}})
        mongo_access.reglages_collection.insert_one(
            {"_id": "global", "taux_usd_eur_micros": 1_000_000, "marge_bp": 0}
        )
        mongo_access.reglages_collection.insert_one(
            {"_id": f"organisme:{ID_ORG_TEST}", "plafond_organisme_centimes": 50}
        )
        fournisseur.attente = TimeoutError("30 minutes")
        generer(client, entetes_admin, suivi_documents)

        suite = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test_video_registre",
            data={"user_prompt": "Bonjour"},
            headers=entetes_admin,
        )

        assert suite.status_code == 402, suite.text


class TestRattrapage:
    @pytest.mark.asyncio
    async def test_une_reservation_orpheline_est_reglee_avec_l_etat_reel_chez_le_fournisseur(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur, monkeypatch
    ):
        fournisseur.attente = TimeoutError("30 minutes")
        video_id = generer(client, entetes_admin, suivi_documents)
        mongo_access.consommation_collection.update_one(
            {"request_id": fournisseur.cle},
            {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(hours=2)}},
        )

        async def etat_chez_le_fournisseur(self, public_id, provider):
            return "termine", "https://example.com/rattrape.mp4", 0.30

        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.verifier_statut_video",
            etat_chez_le_fournisseur,
        )

        await video_service.rattraper_reservations()

        ligne = ligne_du_registre(mongo_access, fournisseur.cle)
        assert ligne["statut"] == "finalisee"
        assert ligne["cost_usd_micros"] == 300_000

        video = mongo_access.video_collection.find_one({"_id": ObjectId(video_id)})
        assert video["status"] == "COMPLETED"
        assert video["video_url"] == "https://example.com/rattrape.mp4"

    @pytest.mark.asyncio
    async def test_une_reservation_recente_n_est_pas_touchee(
        self, client, entetes_admin, mongo_access, suivi_documents, fournisseur, monkeypatch
    ):
        fournisseur.attente = TimeoutError("30 minutes")
        generer(client, entetes_admin, suivi_documents)

        async def etat_chez_le_fournisseur(self, public_id, provider):
            return "termine", "https://example.com/rattrape.mp4", 0.30

        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.verifier_statut_video",
            etat_chez_le_fournisseur,
        )

        await video_service.rattraper_reservations()

        assert ligne_du_registre(mongo_access, fournisseur.cle)["statut"] == "reservee"
