"""Validation des listes d'images et de vidéos document par document (garder_documents_valides)."""

import logging
from datetime import datetime, timezone

import pytest
from app.core.listes import garder_documents_valides
from app.models.image_model import ImageResponse
from app.models.video_model import VideoResponse
from bson import ObjectId

MAINTENANT = datetime.now(timezone.utc)


@pytest.fixture
def journal(caplog):
    """Le logger de l'app ne remonte pas à la racine : on y branche caplog directement."""
    logger = logging.getLogger("app.core.listes")
    logger.addHandler(caplog.handler)
    yield caplog
    logger.removeHandler(caplog.handler)


def _image(**champs):
    document = {
        "_id": ObjectId(), "prompt": "un chat", "image_url": "https://exemple.test/chat.png",
        "user_email": "forme@test.fr", "cost": 0.02, "created_at": MAINTENANT,
    }
    document.update(champs)
    return document


def _champ(modeles, nom):
    """Valeur du champ `nom` de chaque modèle, dans l'ordre."""
    valeurs = []
    for modele in modeles:
        valeurs.append(getattr(modele, nom))
    return valeurs


def test_les_images_completes_sont_toutes_gardees_dans_l_ordre():
    documents = [_image(prompt="premier"), _image(prompt="second")]
    resultat = garder_documents_valides(documents, ImageResponse, "Image")
    assert _champ(resultat, "prompt") == ["premier", "second"]
    assert _champ(resultat, "id") == [str(documents[0]["_id"]), str(documents[1]["_id"])]


def test_une_image_incomplete_est_ecartee_et_journalisee_sans_bloquer_les_autres(journal):
    incomplete = _image()
    del incomplete["image_url"]
    resultat = garder_documents_valides([_image(prompt="bonne"), incomplete], ImageResponse, "Image")
    assert _champ(resultat, "prompt") == ["bonne"]
    assert str(incomplete["_id"]) in journal.text
    assert "image_url" in journal.text


def test_une_image_sans_cout_ni_date_reste_visible():
    ancienne = _image()
    del ancienne["cost"]
    del ancienne["created_at"]
    resultat = garder_documents_valides([ancienne], ImageResponse, "Image")
    assert len(resultat) == 1
    assert resultat[0].cost == 0
    assert resultat[0].created_at is None


def test_une_video_sans_date_est_ecartee():
    bonne = {"_id": ObjectId(), "prompt": "une vague", "user_email": "forme@test.fr", "created_at": MAINTENANT}
    sans_date = {"_id": ObjectId(), "prompt": "un nuage", "user_email": "forme@test.fr"}
    resultat = garder_documents_valides([bonne, sans_date], VideoResponse, "Vidéo")
    assert _champ(resultat, "prompt") == ["une vague"]


def test_la_reponse_garde_la_cle__id_attendue_par_le_front():
    image = _image()
    resultat = garder_documents_valides([image], ImageResponse, "Image")
    assert resultat[0].model_dump(by_alias=True)["_id"] == str(image["_id"])
