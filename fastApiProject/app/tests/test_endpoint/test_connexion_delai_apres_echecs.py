"""
Test : après 5 mots de passe faux, le compte est mis en attente, même avec le bon mot de passe.

C'est la protection par compte contre l'essai de mots de passe en série (users_crud.authentifier_utilisateur :
5 échecs, puis un délai de 30 s qui double à chaque nouvel échec, jusqu'à 15 min). La limite par adresse IP
de la connexion a été relevée à 300 par minute (test de charge du 09/12/2026 : une salle derrière une seule
box se faisait refuser à 60) ; ce test garde la protection par compte, sur laquelle elle s'appuie.
"""

import pytest
from app.core.security import hacher_mot_de_passe

EMAIL = "delai.apres.echecs@test.com"
BON_MOT_DE_PASSE = "Bonmotdepasse1"  # pragma: allowlist secret


@pytest.mark.auth
def test_bon_mot_de_passe_refuse_apres_cinq_echecs(client, mongo_access, suivi_documents):
    mongo_access.utilisateurs_collection.replace_one(
        {"email": EMAIL},
        {
            "email": EMAIL,
            "nom": "Test",
            "prenom": "Delai",
            "matricule": "TEST-DELAI-001",
            "hashed_password": hacher_mot_de_passe(BON_MOT_DE_PASSE),
            "is_active": True,
            "is_configured": True,
            "roles": ["Formé"],
        },
        upsert=True,
    )
    suivi_documents.suivre_document("utilisateurs", mongo_access.utilisateurs_collection.find_one({"email": EMAIL})["_id"])

    for _ in range(5):
        reponse = client.post("/auth/token", data={"username": EMAIL, "password": "Mauvais123"})  # pragma: allowlist secret
        assert reponse.status_code == 401

    reponse = client.post("/auth/token", data={"username": EMAIL, "password": BON_MOT_DE_PASSE})

    assert reponse.status_code == 401
    assert "Trop de tentatives" in reponse.json()["detail"]
