"""Suppression d'un groupe : refusée tant que des sessions le référencent."""

import pytest
from app.services.group_service import GroupService
from bson import ObjectId
from fastapi import HTTPException


class FausseCollectionSessions:
    def __init__(self, sessions):
        self.sessions = sessions

    def count_documents(self, filtre):
        voulus = filtre["group_id"]["$in"]
        return sum(1 for s in self.sessions if s["group_id"] in voulus)


class FausseBase:
    def __init__(self, sessions):
        self.sessions_db = FausseCollectionSessions(sessions)


def _service(sessions):
    svc = GroupService.__new__(GroupService)
    svc.db = FausseBase(sessions)
    return svc


def test_groupe_sans_session_supprimable():
    _service([{"group_id": str(ObjectId())}])._verifier_groupe_sans_session(ObjectId())


def test_groupe_utilise_par_des_sessions_refuse():
    groupe = ObjectId()
    sessions = [
        {"group_id": str(groupe)},
        {"group_id": str(groupe)},
        {"group_id": str(ObjectId())},
    ]
    with pytest.raises(HTTPException) as exc:
        _service(sessions)._verifier_groupe_sans_session(groupe)
    assert exc.value.status_code == 409
    assert "2 session(s)" in exc.value.detail


def test_session_avec_group_id_en_objectid_comptee():
    groupe = ObjectId()
    with pytest.raises(HTTPException) as exc:
        _service([{"group_id": groupe}])._verifier_groupe_sans_session(groupe)
    assert exc.value.status_code == 409
