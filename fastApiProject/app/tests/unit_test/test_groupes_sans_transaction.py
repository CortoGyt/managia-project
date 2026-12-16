"""ajouter_membre / retirer_membre / supprimer_groupe : une seule écriture atomique, sans transaction."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.services.group_service import GroupService
from bson import ObjectId
from fastapi import HTTPException

ORG = str(ObjectId())
GROUPE_ID = str(ObjectId())
USER_ID = str(ObjectId())


def _service(groupe=True, utilisateur=True):
    svc = GroupService.__new__(GroupService)
    svc.client = MagicMock()
    svc.client.start_session.side_effect = AssertionError("aucune transaction attendue")
    svc.groups_col = MagicMock()
    svc.users_col = MagicMock()
    svc.db = MagicMock()
    svc._obtenir_requete_groupes_visibles = lambda _user: {}
    svc._verifier_groupe_sans_session = lambda _id: None
    doc = {"_id": ObjectId(GROUPE_ID), "name": "G", "organism_id": ORG, "membres": []}
    svc.groups_col.find_one.return_value = doc if groupe else None
    svc.groups_col.find_one_and_update.return_value = doc if groupe else None
    svc.users_col.find_one.return_value = {"_id": ObjectId(USER_ID), "organism_id": ORG} if utilisateur else None
    return svc


def test_ajout_de_membre_utilise_addtoset():
    svc = _service()
    svc.ajouter_membre(GROUPE_ID, USER_ID)
    mise_a_jour = svc.groups_col.find_one_and_update.call_args.args[1]
    assert mise_a_jour["$addToSet"] == {"membres": USER_ID}


def test_ajout_de_membre_groupe_introuvable_404():
    with pytest.raises(HTTPException) as exc:
        _service(groupe=False).ajouter_membre(GROUPE_ID, USER_ID)
    assert exc.value.status_code == 404
    assert exc.value.detail == "Groupe introuvable"


def test_ajout_de_membre_utilisateur_introuvable_404():
    with pytest.raises(HTTPException) as exc:
        _service(utilisateur=False).ajouter_membre(GROUPE_ID, USER_ID)
    assert exc.value.status_code == 404
    assert exc.value.detail == f"Utilisateur '{USER_ID}' introuvable"


def test_retrait_de_membre_utilise_pull():
    svc = _service()
    svc.retirer_membre(GROUPE_ID, USER_ID)
    mise_a_jour = svc.groups_col.find_one_and_update.call_args.args[1]
    assert mise_a_jour["$pull"] == {"membres": USER_ID}


def test_retrait_de_membre_groupe_introuvable_404():
    with pytest.raises(HTTPException) as exc:
        _service(groupe=False).retirer_membre(GROUPE_ID, USER_ID)
    assert exc.value.status_code == 404
    assert exc.value.detail == "Groupe introuvable"


def test_suppression_du_groupe():
    svc = _service()
    svc.groups_col.delete_one.return_value = SimpleNamespace(deleted_count=1)
    assert svc.supprimer_groupe(GROUPE_ID)["message"] == f"Groupe {GROUPE_ID} supprimé avec succès"


def test_suppression_du_groupe_introuvable_404():
    svc = _service(groupe=False)
    with pytest.raises(HTTPException) as exc:
        svc.supprimer_groupe(GROUPE_ID)
    assert exc.value.status_code == 404
    assert exc.value.detail == "Groupe introuvable"
