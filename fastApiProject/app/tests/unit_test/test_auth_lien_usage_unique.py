"""Lien d'activation ou de réinitialisation : valable une seule fois (lié au mot de passe du compte)."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from app.core.config import settings
from app.core.security import empreinte_mot_de_passe
from app.services.auth_service import AuthService
from fastapi import HTTPException

EMAIL = "nouveau@exemple.fr"
MOT_DE_PASSE = "Solide2Passe!"


class FausseCollectionUtilisateurs:
    def __init__(self, hash_actuel):
        self.utilisateur = {"email": EMAIL, "hashed_password": hash_actuel}

    def find_one(self, filtre):
        return dict(self.utilisateur)

    def update_one(self, filtre, mise_a_jour):
        self.utilisateur.update(mise_a_jour["$set"])
        return type("Resultat", (), {"modified_count": 1})()


def _lien(hash_au_moment_de_l_envoi):
    contenu = {
        "sub": EMAIL,
        "session_name": "Session",
        "pwd": empreinte_mot_de_passe(hash_au_moment_de_l_envoi),
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    return jwt.encode(contenu, settings.SECRET_KEY.get_secret_value(), algorithm=settings.ALGORITHM)


def _service(collection):
    svc = AuthService.__new__(AuthService)
    svc.obtenir_collection = lambda nom: collection
    return svc


def test_le_lien_active_le_compte_puis_ne_sert_plus():
    collection = FausseCollectionUtilisateurs("PENDING")  # pragma: allowlist secret
    svc = _service(collection)
    lien = _lien("PENDING")  # pragma: allowlist secret

    assert svc.finaliser_inscription(lien, MOT_DE_PASSE) == {"message": "Compte configuré avec succès."}

    with pytest.raises(HTTPException) as erreur:
        svc.finaliser_inscription(lien, "Autre3Passe!")
    assert erreur.value.status_code == 400


def test_un_lien_envoye_avant_un_changement_de_mot_de_passe_est_refuse():
    collection = FausseCollectionUtilisateurs("hash-actuel")
    lien_ancien = _lien("hash-precedent")

    with pytest.raises(HTTPException) as erreur:
        _service(collection).finaliser_inscription(lien_ancien, MOT_DE_PASSE)

    assert erreur.value.status_code == 400
    assert collection.utilisateur["hashed_password"] == "hash-actuel"  # pragma: allowlist secret
