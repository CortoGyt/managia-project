"""
Tests du matricule des utilisateurs : enregistré à la création, absent sur les anciens comptes sans rien casser,
et refus en 409 d'un matricule en doublon.
"""

from datetime import datetime, timezone

import pytest
from app.core.exceptions import DuplicateResourceException
from app.crud.users_crud import UserCRUD
from app.models.users_model import UserCreate
from fastapi import status


def test_la_creation_d_un_utilisateur_enregistre_le_matricule(
    client, mongo_access, headers_superadmin, suivi_documents, db_organisme_factory
):
    org_id = str(db_organisme_factory(org_code="MATPRS")["_id"])
    email = "matricule.test.user@example.com"
    mongo_access.utilisateurs_collection.delete_many({"email": email})

    response = client.post(
        "/users/management/create",
        headers=headers_superadmin,
        json={
            "email": email,
            "prenom": "Marcel",
            "nom": "Ula",
            "organism_id": org_id,
            "roles": ["Formateur"],
            "password": "SecurePass123!",  # pragma: allowlist secret
        },
    )

    assert response.status_code == 201, response.text
    compte = mongo_access.utilisateurs_collection.find_one({"email": email})
    suivi_documents.suivre_document("utilisateurs", compte["_id"])
    assert response.json()["matricule"].startswith("MATPRS-")
    assert response.json()["matricule"] == compte["matricule"]


def test_un_utilisateur_historique_sans_matricule_ne_casse_rien(
    client, mongo_access, headers_superadmin, suivi_documents, db_organisme_factory
):
    """Un ancien compte inséré sans clé matricule : la lecture et la liste répondent 200 avec matricule à null."""
    organisme = db_organisme_factory(org_code="LEGACYNULL")
    email = "legacy.test.user@example.com"
    resultat = mongo_access.utilisateurs_collection.insert_one({
        "email": email,
        "prenom": "Legacy",
        "nom": "User",
        "organism_id": organisme["_id"],
        "roles": ["Formateur"],
        "hashed_password": "PENDING",  # pragma: allowlist secret
        "is_active": True,
        "is_configured": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document("utilisateurs", resultat.inserted_id)

    lecture = client.get(f"/users/management/user/{email}", headers=headers_superadmin)
    assert lecture.status_code == 200, lecture.text
    assert lecture.json()["matricule"] is None

    liste = client.get("/users/management/accessible", headers=headers_superadmin)
    assert liste.status_code == 200, liste.text
    entree = None
    for utilisateur in liste.json():
        if utilisateur["email"] == email:
            entree = utilisateur
    assert entree is not None
    assert entree["matricule"] is None


def test_un_matricule_en_doublon_renvoie_409(suivi_documents, monkeypatch, mongo_access, db_organisme_factory):
    """
    La DuplicateKeyError de l'index unique est convertie en DuplicateResourceException (409), pas en 500.
    Le générateur est forcé à renvoyer toujours la même valeur : en fonctionnement normal, le compteur atomique
    empêche ce cas.
    """
    org_id = str(db_organisme_factory(org_code="DUPMAT")["_id"])
    matricule = "DUPMAT-MC-999"
    monkeypatch.setattr("app.crud.users_crud.generer_matricule", lambda org_code, prenom, nom: matricule)
    user_crud = UserCRUD()

    premier = user_crud.creer_utilisateur(UserCreate(
        email="duptest.user1@example.com",
        prenom="Duplicate",
        nom="Collision",
        organism_id=org_id,
        password="SecurePass123!",  # pragma: allowlist secret
    ))
    suivi_documents.suivre_document("utilisateurs", premier["_id"])
    assert premier["matricule"] == matricule

    with pytest.raises(DuplicateResourceException) as erreur:
        user_crud.creer_utilisateur(UserCreate(
            email="duptest.user2@example.com",
            prenom="Different",
            nom="Person",
            organism_id=org_id,
            password="SecurePass123!",  # pragma: allowlist secret
        ))

    assert erreur.value.status_code == status.HTTP_409_CONFLICT
    assert erreur.value.message == "Matricule already exists"
    assert matricule in erreur.value.log_details
    assert "duptest.user2@example.com" in erreur.value.log_details
    http_exc = erreur.value.vers_exception_http()
    assert http_exc.status_code == status.HTTP_409_CONFLICT
    assert http_exc.detail == "Matricule already exists"
    assert mongo_access.utilisateurs_collection.find_one({"email": "duptest.user2@example.com"}) is None
