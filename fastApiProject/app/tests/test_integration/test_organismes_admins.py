"""
Test d'intégration : gestion des administrateurs d'un organisme (routes réservées au SuperAdmin) :
ajout, retrait, transfert du rôle principal et protection du dernier administrateur. Le front s'en sert
dans le bloc « Administrateurs » de la gestion des organismes.

Les vérifications portent sur l'état en base (organisme et compte), pas sur la forme exacte des réponses.
"""
from datetime import datetime, timezone

import pytest
from bson import ObjectId


@pytest.fixture
def organisme(mongo_access, suivi_documents):
    """Organisme de test sans administrateur, nettoyé après le test."""
    resultat = mongo_access.organismes_collection.insert_one({
        "nom": "Organisme Admins Test",
        "adresse": "1 rue du Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@admins.test",
        "org_code": f"ADM{ObjectId()}",
        "admin_ids": [],
        "primary_admin_id": None,
        "created_at": datetime.now(timezone.utc),
    })
    suivi_documents.suivre_document("organismes", resultat.inserted_id)
    return str(resultat.inserted_id)


@pytest.fixture
def fabrique_admin(fabrique_utilisateur_en_base):
    """Compte Admin sans organisme ; renvoie son identifiant (chaîne)."""
    def _creer(**kwargs):
        return str(fabrique_utilisateur_en_base(roles=["Admin"], **kwargs)["_id"])
    return _creer


def _org(mongo_access, org_id):
    return mongo_access.organismes_collection.find_one({"_id": ObjectId(org_id)})


def _organisme_du_compte(mongo_access, user_id):
    return mongo_access.utilisateurs_collection.find_one({"_id": ObjectId(user_id)}).get("organism_id")


def _ajouter(client, entetes, org_id, admin_id):
    return client.post(f"/organismes/{org_id}/admins", params={"admin_user_id": admin_id}, headers=entetes)


class TestAjoutAdministrateur:
    def test_ajout_d_un_admin_libre_le_rattache_et_le_rend_principal(
        self, client, entetes_superadmin, mongo_access, organisme, fabrique_admin
    ):
        admin = fabrique_admin(prenom="Jean", nom="Dupont")

        reponse = _ajouter(client, entetes_superadmin, organisme, admin)

        assert reponse.status_code == 200, reponse.text
        org = _org(mongo_access, organisme)
        assert org["admin_ids"] == [admin]
        assert org["primary_admin_id"] == admin
        assert _organisme_du_compte(mongo_access, admin) == ObjectId(organisme)

        liste = client.get(f"/organismes/{organisme}/admins", headers=entetes_superadmin)
        assert liste.status_code == 200, liste.text
        principaux = []
        for admin_liste in liste.json():
            principaux.append(admin_liste["is_primary"])
            assert "hashed_password" not in admin_liste
        assert principaux == [True]
        compte = mongo_access.utilisateurs_collection.find_one({"_id": ObjectId(admin)})
        assert liste.json()[0]["prenom"] == "Jean"
        assert liste.json()[0]["nom"] == "Dupont"
        assert liste.json()[0]["email"] == compte["email"]

    def test_refuse_un_admin_deja_rattache_a_un_autre_organisme(
        self, client, entetes_superadmin, mongo_access, organisme, fabrique_admin
    ):
        autre_organisme = ObjectId()
        admin = fabrique_admin(organism_id=autre_organisme)

        reponse = _ajouter(client, entetes_superadmin, organisme, admin)

        assert reponse.status_code == 400, reponse.text
        assert "déjà rattaché" in reponse.json()["detail"]
        assert _org(mongo_access, organisme)["admin_ids"] == []
        assert _organisme_du_compte(mongo_access, admin) == autre_organisme

    def test_refuse_un_compte_sans_role_admin(
        self, client, entetes_superadmin, mongo_access, organisme, fabrique_utilisateur_en_base
    ):
        forme = str(fabrique_utilisateur_en_base(roles=["Formé"])["_id"])

        reponse = _ajouter(client, entetes_superadmin, organisme, forme)

        assert reponse.status_code == 400, reponse.text
        assert _org(mongo_access, organisme)["admin_ids"] == []

    def test_refuse_un_identifiant_invalide(self, client, entetes_superadmin, organisme):
        reponse = _ajouter(client, entetes_superadmin, organisme, "pas-un-id")

        assert reponse.status_code == 400, reponse.text


class TestRetraitAdministrateur:
    def test_retrait_detache_le_compte_et_le_principal_passe_au_suivant(
        self, client, entetes_superadmin, mongo_access, organisme, fabrique_admin
    ):
        premier, second = fabrique_admin(), fabrique_admin()
        assert _ajouter(client, entetes_superadmin, organisme, premier).status_code == 200
        assert _ajouter(client, entetes_superadmin, organisme, second).status_code == 200
        assert _org(mongo_access, organisme)["primary_admin_id"] == premier

        reponse = client.delete(f"/organismes/{organisme}/admins/{premier}", headers=entetes_superadmin)

        assert reponse.status_code == 200, reponse.text
        org = _org(mongo_access, organisme)
        assert org["admin_ids"] == [second]
        assert org["primary_admin_id"] == second
        assert _organisme_du_compte(mongo_access, premier) is None

    def test_refuse_de_retirer_le_dernier_administrateur(
        self, client, entetes_superadmin, mongo_access, organisme, fabrique_admin
    ):
        seul = fabrique_admin()
        assert _ajouter(client, entetes_superadmin, organisme, seul).status_code == 200

        reponse = client.delete(f"/organismes/{organisme}/admins/{seul}", headers=entetes_superadmin)

        assert reponse.status_code == 400, reponse.text
        assert "dernier administrateur" in reponse.json()["detail"]
        assert _org(mongo_access, organisme)["admin_ids"] == [seul]
        assert _organisme_du_compte(mongo_access, seul) == ObjectId(organisme)


class TestTransfertAdministrateurPrincipal:
    def test_transfert_vers_un_admin_lie_puis_refus_vers_un_admin_non_lie(
        self, client, entetes_superadmin, mongo_access, organisme, fabrique_admin
    ):
        premier, second, etranger = fabrique_admin(), fabrique_admin(), fabrique_admin()
        assert _ajouter(client, entetes_superadmin, organisme, premier).status_code == 200
        assert _ajouter(client, entetes_superadmin, organisme, second).status_code == 200

        reponse = client.post(f"/organismes/{organisme}/admins/{second}/transfer-primary", headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text
        assert _org(mongo_access, organisme)["primary_admin_id"] == second

        reponse = client.post(f"/organismes/{organisme}/admins/{etranger}/transfer-primary", headers=entetes_superadmin)
        assert reponse.status_code == 400, reponse.text
        assert _org(mongo_access, organisme)["primary_admin_id"] == second


class TestAccesReserveAuSuperAdmin:
    def test_un_admin_d_organisme_ne_peut_ni_ajouter_ni_retirer_ni_transferer(
        self, client, entetes_superadmin, entetes_admin, mongo_access, organisme, fabrique_admin
    ):
        premier, second = fabrique_admin(), fabrique_admin()
        assert _ajouter(client, entetes_superadmin, organisme, premier).status_code == 200

        assert _ajouter(client, entetes_admin, organisme, second).status_code == 403
        assert client.delete(f"/organismes/{organisme}/admins/{premier}", headers=entetes_admin).status_code == 403
        assert client.post(
            f"/organismes/{organisme}/admins/{premier}/transfer-primary", headers=entetes_admin
        ).status_code == 403
        assert client.get(f"/organismes/{organisme}/admins", headers=entetes_admin).status_code == 403

        org = _org(mongo_access, organisme)
        assert org["admin_ids"] == [premier]
        assert org["primary_admin_id"] == premier
