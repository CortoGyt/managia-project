"""Réponses EdenAI réalistes (format v2) passées dans le vrai client.

Seul l'envoi HTTP (envoyer_edenai_avec_reessai) est remplacé : la lecture de la réponse est
celle de l'application. Les autres tests remplacent le client entier et n'auraient pas vu
la perte de la branche vidéo (commit c1d7366, public_id rangé sous « data »).
"""

import asyncio
from types import SimpleNamespace

import pytest
from app.connector import eden_client as module_eden
from app.connector.eden_client import EdenAIClient
from app.factory.domain.models.image import ImageModel
from app.factory.domain.models.text import TextModel
from app.factory.domain.models.video import VideoModel
from app.services import video_service as module_video
from app.services.base import ServiceBase
from app.services.video_service import VideoService

CLE_FACTICE = "factice"  # pragma: allowlist secret


def _modele(classe, model_id, type_, provider, endpoint):
    return classe({
        "model_id": model_id,
        "type": type_,
        "provider": provider,
        "model_path": model_id,
        "endpoint": endpoint,
        "is_active": True,
    })


def _texte():
    return _modele(TextModel, "mistral-small", "text", "mistral", "https://api.edenai.run/v2/text/generation/")


def _image():
    return _modele(ImageModel, "dall-e-3", "image", "openai", "https://api.edenai.run/v2/image/generation/")


def _video():
    return _modele(VideoModel, "amazon-nova-reel-1-0", "video", "aws", "https://api.edenai.run/v2/video/generation_async/")


@pytest.fixture
def reponse_http(monkeypatch):
    """Remplace l'envoi HTTP : le test fixe le JSON que « renvoie » EdenAI."""
    etat = {"json": {}, "payloads": []}

    async def faux_envoi(url, headers, payload, **kwargs):
        etat["payloads"].append(payload)
        return SimpleNamespace(status_code=200, text="", json=lambda: etat["json"])

    monkeypatch.setattr(module_eden, "envoyer_edenai_avec_reessai", faux_envoi)
    return etat


def _appeler(modele, prompt="Un chat"):
    return asyncio.run(EdenAIClient(api_key=CLE_FACTICE).appeler_modele_via_fabrique(modele, prompt))


def test_texte_lit_le_texte_et_le_cout_du_fournisseur(reponse_http):
    reponse_http["json"] = {"mistral": {"status": "success", "generated_text": "Bonjour", "cost": 0.0002}}

    resultat = _appeler(_texte())

    assert resultat["generated_response"] == "Bonjour"
    assert resultat["cost"] == 0.0002
    assert "error" not in resultat


def test_image_lit_l_url_dans_items(reponse_http):
    reponse_http["json"] = {
        "openai": {
            "status": "success",
            "items": [{"image": "...", "image_resource_url": "https://exemple.test/image.png"}],
            "cost": 0.04,
        }
    }

    resultat = _appeler(_image())

    assert resultat["image_url"] == "https://exemple.test/image.png"
    assert resultat["cost"] == 0.04


def test_video_renvoie_le_public_id_au_premier_niveau(reponse_http):
    reponse_http["json"] = {"public_id": "abc-123", "status": "processing", "results": {}}

    resultat = _appeler(_video())

    assert resultat["public_id"] == "abc-123"
    assert "data" not in resultat


class _Videos:
    def __init__(self):
        self.documents = []

    def inserer_video(self, document):
        self.documents.append(document)


class _Registre:
    def __init__(self):
        self.reservations = []

    def reserver_video(self, **kwargs):
        self.reservations.append(kwargs)


def test_soumission_video_complete_cree_la_fiche_en_attente(reponse_http, monkeypatch):
    """Du JSON d'EdenAI jusqu'à la réservation et la fiche « PENDING » qui lance le suivi."""
    reponse_http["json"] = {"public_id": "abc-123", "status": "processing", "results": {}}
    videos, registre = _Videos(), _Registre()
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr(module_video, "VideoCRUD", lambda: videos)
    monkeypatch.setattr(module_video, "ConsommationService", lambda: registre)
    service = VideoService(EdenAIClient(api_key=CLE_FACTICE))
    monkeypatch.setattr(service, "_compter_tokens", lambda texte: 3)

    fiche = asyncio.run(service.creer_video_en_attente(_video(), "Un chat", "eleve@example.com", "org-1"))

    assert fiche["public_id"] == "abc-123"
    assert fiche["video_url"] == "PENDING"
    assert [r["public_id"] for r in registre.reservations] == ["abc-123"]
    assert len(videos.documents) == 1
