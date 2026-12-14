"""
Tests d'autorisation RBAC pour la lecture des groupes.

- SuperAdmin : voit les groupes de tous les organismes
- Admin : voit uniquement les groupes de son organisme (surcharge silencieuse si un autre organisme est demandé)
- Formé : voit uniquement les groupes dont il est membre

Endpoints concernés :
- GET /groups/all - liste des groupes avec filtre organisme optionnel
- GET /groups/{group_id} - récupération d'un groupe unique
- GET /groups/{group_id}/members - liste des membres (IDs uniquement)
- GET /groups/{group_id}/members/details - liste des membres avec détails utilisateur
"""

from datetime import datetime, timezone

import pytest
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId

MOT_DE_PASSE_FORME = "TestPassword123!"  # pragma: allowlist secret


def _entetes(jeton):
    return {"Authorization": f"Bearer {jeton}"}


def _entetes_forme(client, email):
    response = client.post("/auth/token", data={"username": email, "password": MOT_DE_PASSE_FORME})
    assert response.status_code == 200, f"Échec de la connexion : {response.json()}"
    return _entetes(response.json()["access_token"])


@pytest.mark.groups
class TestDroitsSurLesGroupes:
    """Tests RBAC pour les endpoints de lecture de groupes."""

    @pytest.fixture
    def groupes_deux_organismes(
        self, mongo_access, suivi_documents, fabrique_utilisateur_en_base, fabrique_groupe_en_base
    ):
        """
        - Organisme de test (A) : group_a, dont forme_a est membre
        - Organisme B (créé ici) : group_b, dont forme_a n'est pas membre
        """
        org_b_id = ObjectId()
        mongo_access.organismes_collection.insert_one({
            "_id": org_b_id,
            "nom": f"Organisme B RBAC {org_b_id}",
            "adresse": "2 rue de Test",
            "ville": "Ville B",
            "code_postal": "00001",
            "contact": f"orgb.{org_b_id}@test.org",
            "org_code": f"RBAC{org_b_id}",
            "created_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("organismes", org_b_id)

        forme_a = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=ID_ORG_TEST, password=MOT_DE_PASSE_FORME)
        # organism_id en chaîne, comme l'écrit l'application à la création d'un groupe
        group_a = fabrique_groupe_en_base(
            name=f"group-a-rbac-{ObjectId()}", organism_id=str(ID_ORG_TEST), membres=[str(forme_a["_id"])]
        )
        group_b = fabrique_groupe_en_base(name=f"group-b-rbac-{ObjectId()}", organism_id=str(org_b_id), membres=[])

        return {
            "org_b": org_b_id,
            "forme_a_email": forme_a["email"],
            "group_a": str(group_a["_id"]),
            "group_b": str(group_b["_id"]),
        }

    def test_superadmin_voit_tous_les_groupes(self, client, tokens_de_connexion, groupes_deux_organismes):
        """GET /groups/all par le SuperAdmin : les groupes des deux organismes sont renvoyés."""
        response = client.get("/groups/all", headers=_entetes(tokens_de_connexion["superadmin"]))

        assert response.status_code == 200, response.text
        identifiants = []
        for groupe in response.json():
            identifiants.append(groupe["_id"])
        assert groupes_deux_organismes["group_a"] in identifiants
        assert groupes_deux_organismes["group_b"] in identifiants

    def test_admin_demandant_un_autre_organisme_garde_le_sien(
        self, client, tokens_de_connexion, groupes_deux_organismes
    ):
        """GET /groups/all?organism_id=<org B> par un Admin de l'organisme A : l'organisme demandé
        est silencieusement remplacé par le sien, seuls ses groupes sont renvoyés."""
        org_b_id = groupes_deux_organismes["org_b"]

        response = client.get(
            f"/groups/all?organism_id={org_b_id!s}", headers=_entetes(tokens_de_connexion["admin"])
        )

        assert response.status_code == 200, response.text
        identifiants = []
        for groupe in response.json():
            identifiants.append(groupe["_id"])
            assert groupe["organism_id"] == str(ID_ORG_TEST)
        assert groupes_deux_organismes["group_a"] in identifiants
        assert groupes_deux_organismes["group_b"] not in identifiants

    def test_forme_lit_un_groupe_dont_il_est_membre(self, client, groupes_deux_organismes):
        """GET /groups/{id} par un Formé membre du groupe : 200, groupe renvoyé."""
        entetes = _entetes_forme(client, groupes_deux_organismes["forme_a_email"])

        response = client.get(f"/groups/{groupes_deux_organismes['group_a']}", headers=entetes)

        assert response.status_code == 200, response.text
        assert response.json()["_id"] == groupes_deux_organismes["group_a"]

    def test_un_groupe_hors_de_portee_repond_404(self, client, tokens_de_connexion, groupes_deux_organismes):
        """GET /groups/{id} sur un groupe de l'organisme B : 404 (pas 403) pour le Formé non membre
        comme pour l'Admin de l'organisme A."""
        url = f"/groups/{groupes_deux_organismes['group_b']}"

        entetes_forme = _entetes_forme(client, groupes_deux_organismes["forme_a_email"])
        response = client.get(url, headers=entetes_forme)
        assert response.status_code == 404, response.text

        response = client.get(url, headers=_entetes(tokens_de_connexion["admin"]))
        assert response.status_code == 404, response.text

    def test_forme_refuse_sur_les_endpoints_des_membres(self, client, groupes_deux_organismes):
        """Le Formé : 404 sur /members d'un groupe dont il n'est pas membre,
        403 sur /members/details (route réservée à l'encadrement)."""
        group_b_id = groupes_deux_organismes["group_b"]
        entetes = _entetes_forme(client, groupes_deux_organismes["forme_a_email"])

        response_members = client.get(f"/groups/{group_b_id}/members", headers=entetes)
        assert response_members.status_code == 404, response_members.text

        response_details = client.get(f"/groups/{group_b_id}/members/details", headers=entetes)
        assert response_details.status_code == 403, response_details.text
