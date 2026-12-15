"""
Visibilité des sessions selon le rôle (GET /sessions/all_session/ et GET /sessions/get/{id}) :
le SuperAdmin voit tout, l'Admin les sessions de son organisme, le Formateur celles qui lui sont assignées
(dans tout organisme), le Formé celles de ses groupes ; une session hors périmètre lue directement répond 404.
"""

from datetime import datetime, timedelta, timezone

import pytest
from app.auth.oauth2 import creer_token_acces
from app.tests.conftest import ID_ORG_TEST

A1 = "Session A1 (formateur_1, org_a)"
A2 = "Session A2 (formateur_2, org_a)"
B1 = "Session B1 (formateur_3, org_b)"
C1 = "Session C1 (formateur_1, org_c)"


def _entetes(email: str) -> dict:
    jeton = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {jeton}"}


def _noms_visibles(client, headers):
    reponse = client.get("/sessions/all_session/", headers=headers)
    assert reponse.status_code == 200, reponse.text
    noms = set()
    for session in reponse.json():
        noms.add(session["session_name"])
    return noms


@pytest.fixture
def sessions_multi_organismes(
    mongo_access, db_organisme_factory, fabrique_utilisateur_en_base, fabrique_groupe_en_base, fabrique_session_en_base
):
    """
    Organisme A (organisme de test) : A1 (formateur 1) et A2 (formateur 2), pour un groupe dont le Formé A est membre.
    Organisme B : B1 (formateur 3). Organisme C : C1 (formateur 1, assigné hors de son organisme).
    """
    org_b = str(db_organisme_factory(org_code="TESTORG_VIS_B")["_id"])
    org_c = str(db_organisme_factory(org_code="TESTORG_VIS_C")["_id"])
    formateur_1 = mongo_access.utilisateurs_collection.find_one({"email": "test.formateur@test.com"})
    formateur_2 = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=ID_ORG_TEST)
    formateur_3 = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org_b)
    forme_a = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=ID_ORG_TEST)
    groupe_a = fabrique_groupe_en_base(name="Groupe visibilité A", organism_id=str(ID_ORG_TEST), membres=[str(forme_a["_id"])])
    groupe_b = fabrique_groupe_en_base(name="Groupe visibilité B", organism_id=org_b, membres=[])
    groupe_c = fabrique_groupe_en_base(name="Groupe visibilité C", organism_id=org_c, membres=[])

    debut = datetime(2025, 3, 1, 9, 0, tzinfo=timezone.utc)
    sessions = (
        (A1, formateur_1, groupe_a, str(ID_ORG_TEST)),
        (A2, formateur_2, groupe_a, str(ID_ORG_TEST)),
        (B1, formateur_3, groupe_b, org_b),
        (C1, formateur_1, groupe_c, org_c),
    )
    identifiants = {}
    for nom, formateur, groupe, organisme in sessions:
        session = fabrique_session_en_base(
            session_name=nom,
            organization_id=organisme,
            formateur_id=str(formateur["_id"]),
            group_id=str(groupe["_id"]),
            start_time=debut,
            end_time=debut + timedelta(hours=2),
            status="En cours",
            model_allocation=[],
        )
        identifiants[nom] = str(session["_id"])

    return {"forme_a": forme_a["email"], "sessions": identifiants}


@pytest.mark.sessions
class TestVisibiliteDesSessionsParPerimetre:

    def test_superadmin_voit_les_sessions_de_tous_les_organismes(
        self, client, tokens_de_connexion, sessions_multi_organismes
    ):
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        noms = _noms_visibles(client, headers)

        assert {A1, A2, B1, C1}.issubset(noms), noms

    def test_admin_ne_voit_que_les_sessions_de_son_organisme(
        self, client, tokens_de_connexion, sessions_multi_organismes
    ):
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        noms = _noms_visibles(client, headers)

        assert A1 in noms
        assert A2 in noms
        assert B1 not in noms
        assert C1 not in noms

    def test_formateur_ne_voit_que_les_sessions_qui_lui_sont_assignees(self, client, sessions_multi_organismes):
        """La visibilité du Formateur est personnelle (formateur_id), pas limitée à son organisme."""
        noms = _noms_visibles(client, _entetes("test.formateur@test.com"))

        assert A1 in noms
        assert C1 in noms
        assert A2 not in noms
        assert B1 not in noms

    def test_forme_ne_voit_que_les_sessions_de_ses_groupes(self, client, sessions_multi_organismes):
        noms = _noms_visibles(client, _entetes(sessions_multi_organismes["forme_a"]))

        assert A1 in noms
        assert A2 in noms
        assert B1 not in noms

    def test_lecture_directe_hors_perimetre_renvoie_404(self, client, tokens_de_connexion, sessions_multi_organismes):
        """404 et non 403 : on ne révèle pas l'existence de la session."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        reponse = client.get(f"/sessions/get/{sessions_multi_organismes['sessions'][B1]}", headers=headers)

        assert reponse.status_code == 404, reponse.text
