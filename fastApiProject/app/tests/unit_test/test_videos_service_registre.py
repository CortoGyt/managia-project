"""Tests unitaires du service vidéo branché sur le registre : réservation, règlement et rattrapage.

Le fournisseur, la base de vidéos et le service du registre sont remplacés par des faux.
"""

import logging
from datetime import datetime, timedelta, timezone

import pytest
from app.core.exceptions import ExternalServiceException
from app.services import video_service as module_video
from app.services.base import ServiceBase
from app.services.video_service import VideoService
from bson import ObjectId


@pytest.fixture
def journal(caplog):
    """Le logger de l'application ne propage pas vers la racine : on y branche la capture de pytest."""
    journal = logging.getLogger("app.services.video_service")
    journal.addHandler(caplog.handler)
    yield caplog
    journal.removeHandler(caplog.handler)


class ModeleFactice:
    model = "amazon-nova-reel-1-0"
    provider = "amazon"


class FournisseurFactice:
    def __init__(self):
        self.soumission = {"public_id": "pub-1", "cost": 0.0}
        self.attente = ("https://example.com/v.mp4", 0.42)
        self.suivi = ("en_cours", None, 0.0)

    async def appeler_modele_via_fabrique(self, modele, prompt):
        return self.soumission

    async def attendre_video(self, public_id, provider):
        if isinstance(self.attente, Exception):
            raise self.attente
        return self.attente

    async def verifier_statut_video(self, public_id, provider):
        return self.suivi


class VideosFactices:
    def __init__(self):
        self.documents = {}
        self.mises_a_jour = []

    def inserer_video(self, document):
        self.documents[str(document["_id"])] = dict(document)

    def obtenir_video_par_id(self, video_id):
        document = self.documents.get(str(video_id))
        if document is None:
            return None
        copie = dict(document)
        copie["_id"] = str(copie["_id"])
        return copie

    def mettre_a_jour_statut_video(self, target_id, video_url, cost, status):
        self.mises_a_jour.append((target_id, video_url, cost, status))

    def mettre_a_jour_erreur_video(self, target_id, error):
        self.mises_a_jour.append((target_id, "FAILED", None, "ERROR"))


class RegistreFactice:
    def __init__(self):
        self.reservations = []
        self.finalisations = []
        self.liberations = []
        self.ouvertes = []

    def reserver_video(self, **kwargs):
        self.reservations.append(kwargs)

    def finaliser_video(self, **kwargs):
        self.finalisations.append(kwargs)
        return True

    def liberer_video(self, **kwargs):
        self.liberations.append(kwargs)
        return True

    def reservations_ouvertes_avant(self, limite):
        return self.ouvertes


@pytest.fixture
def fournisseur():
    return FournisseurFactice()


@pytest.fixture
def videos():
    return VideosFactices()


@pytest.fixture
def registre():
    return RegistreFactice()


@pytest.fixture
def service(monkeypatch, fournisseur, videos, registre):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr(module_video, "VideoCRUD", lambda: videos)
    monkeypatch.setattr(module_video, "ConsommationService", lambda: registre)
    service = VideoService(fournisseur)
    monkeypatch.setattr(service, "_compter_tokens", lambda texte: 7)
    return service


async def creer(service, **surcharges):
    parametres = {
        "model_instance": ModeleFactice(),
        "prompt": "Un chat",
        "user_email": "eleve@example.com",
        "organism_id": "org-1",
    }
    parametres.update(surcharges)
    return await service.creer_video_en_attente(**parametres)


class TestSoumission:

    @pytest.mark.asyncio
    async def test_sans_public_id_aucune_reservation(
        self, service, fournisseur, registre
    ):
        fournisseur.soumission = {"cost": 0.1}
        with pytest.raises(ExternalServiceException) as erreur:
            await creer(service)
        assert erreur.value.log_details == "EdenAI a échoué : aucun public_id reçu à la soumission de la vidéo"
        assert registre.reservations == []


def reservation_ouverte(video_id, public_id="pub-1", age=timedelta(hours=2)):
    return {
        "request_id": f"video:{public_id}",
        "ref_id": str(video_id),
        "organism_id": "org-1",
        "created_at": datetime.now(timezone.utc) - age,
    }


class TestRattrapage:

    @pytest.mark.asyncio
    async def test_video_en_echec_est_liberee(
        self, service, fournisseur, registre, videos
    ):
        video = await creer(service)
        registre.ouvertes = [reservation_ouverte(video["_id"])]
        fournisseur.suivi = ("echec", None, 0.0)
        bilan = await service.rattraper_reservations()
        assert bilan == {"finalisees": 0, "liberees": 1, "ouvertes": 0}
        assert videos.mises_a_jour[-1][3] == "FAILED"
        assert len(registre.liberations) == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("etat", ["en_cours", "inconnu"])
    async def test_etat_non_definitif_laisse_la_reservation_ouverte(
        self, service, fournisseur, registre, videos, etat
    ):
        video = await creer(service)
        registre.ouvertes = [reservation_ouverte(video["_id"])]
        fournisseur.suivi = (etat, None, 0.0)
        bilan = await service.rattraper_reservations()
        assert bilan == {"finalisees": 0, "liberees": 0, "ouvertes": 1}
        assert registre.finalisations == []
        assert registre.liberations == []

    @pytest.mark.asyncio
    async def test_fournisseur_inconnu_laisse_la_reservation_ouverte(
        self, service, registre, videos
    ):
        video = await creer(service)
        videos.documents[str(video["_id"])].pop("provider")
        registre.ouvertes = [reservation_ouverte(video["_id"])]
        bilan = await service.rattraper_reservations()
        assert bilan == {"finalisees": 0, "liberees": 0, "ouvertes": 1}

    @pytest.mark.asyncio
    async def test_video_supprimee_laisse_la_reservation_ouverte(
        self, service, registre
    ):
        registre.ouvertes = [reservation_ouverte(ObjectId())]
        bilan = await service.rattraper_reservations()
        assert bilan == {"finalisees": 0, "liberees": 0, "ouvertes": 1}

    @pytest.mark.asyncio
    async def test_reservation_tres_ancienne_encore_en_cours_est_signalee(
        self, service, fournisseur, registre, journal
    ):
        video = await creer(service)
        registre.ouvertes = [reservation_ouverte(video["_id"], age=timedelta(hours=7))]
        fournisseur.suivi = ("en_cours", None, 0.0)
        with journal.at_level("CRITICAL"):
            await service.rattraper_reservations()
        assert (
            "[RATTRAPAGE] Vidéo pub-1 réservée depuis plus de 6 h, état « en_cours » : à contrôler" in journal.text
        )
