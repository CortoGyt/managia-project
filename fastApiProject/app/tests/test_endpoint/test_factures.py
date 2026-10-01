"""Tests d'endpoint des brouillons de facture (/factures).

Fixtures du dépôt utilisées : client, login_tokens, org_id_str, doc_tracker, mongo_access.
Chaque test ne touche que les documents qu'il crée lui-même : les factures sont suivies
par doc_tracker, et l'organisme client créé pour les tests est supprimé à la fin.
"""

import uuid

import pytest
from app.utils.id_utils import to_object_id
from bson import ObjectId


def ligne_valide(description="Formation Python", quantite_centiemes=300, prix=1999, taux=2000):
    return {
        "description": description,
        "quantite_centiemes": quantite_centiemes,
        "prix_unitaire_ht_cents": prix,
        "taux_tva_bp": taux,
    }


@pytest.fixture
def superadmin_headers(login_tokens):
    return {"Authorization": f"Bearer {login_tokens['superadmin']}"}


@pytest.fixture
def admin_headers(login_tokens):
    return {"Authorization": f"Bearer {login_tokens['admin']}"}


@pytest.fixture
def formateur_headers(login_tokens):
    return {"Authorization": f"Bearer {login_tokens['formateur']}"}


@pytest.fixture
def organisme_client(client, superadmin_headers, doc_tracker, mongo_access):
    """Crée un second organisme, utilisé comme client des factures, et renvoie son identifiant."""
    suffixe = uuid.uuid4().hex[:6].upper()
    donnees = {
        "nom": f"Client Facture {suffixe}",
        "adresse": "10 rue du Client",
        "ville": "Nantes",
        "code_postal": "44000",
        "contact": f"client.{suffixe.lower()}@test.com",
        "org_code": f"FAC{suffixe}",
    }
    reponse = client.post("/organismes/", json=donnees, headers=superadmin_headers)
    assert reponse.status_code in [200, 201], reponse.text

    organisme_id = reponse.json().get("_id") or reponse.json().get("id")
    doc_tracker.track("organismes", organisme_id)
    preference = mongo_access.preference_collection.find_one(
        {"organism_id": to_object_id(organisme_id)}
    )
    if preference:
        doc_tracker.track("preference", preference["_id"])
    return organisme_id


def creer_brouillon(client, headers, doc_tracker, client_id, **surcharges):
    corps = {"client_id": client_id, "lignes": [ligne_valide()]}
    corps.update(surcharges)
    reponse = client.post("/factures/", json=corps, headers=headers)
    assert reponse.status_code == 201, reponse.text
    donnees = reponse.json()
    doc_tracker.track("facture", donnees["_id"])
    return donnees


class TestFacturesBrouillons:

    # ---------- accès ----------

    def test_le_formateur_est_refuse_partout(self, client, formateur_headers, organisme_client):
        identifiant = str(ObjectId())
        corps = {"client_id": organisme_client, "lignes": [ligne_valide()]}

        assert client.post("/factures/", json=corps, headers=formateur_headers).status_code == 403
        assert client.get("/factures/", headers=formateur_headers).status_code == 403
        assert client.get(f"/factures/{identifiant}", headers=formateur_headers).status_code == 403
        assert client.patch(
            f"/factures/{identifiant}", json={"mention_tva": "x"}, headers=formateur_headers
        ).status_code == 403
        assert client.delete(f"/factures/{identifiant}", headers=formateur_headers).status_code == 403

    def test_sans_authentification_est_refuse(self, client, organisme_client):
        corps = {"client_id": organisme_client, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps).status_code == 401
        assert client.get("/factures/").status_code == 401

    # ---------- création ----------

    def test_admin_cree_un_brouillon(self, client, admin_headers, org_id_str, organisme_client, doc_tracker):
        facture = creer_brouillon(client, admin_headers, doc_tracker, organisme_client)

        assert facture["type"] == "facture"
        assert facture["statut"] == "brouillon"
        assert facture["numero"] is None
        assert facture["emetteur_id"] == org_id_str
        assert facture["client_id"] == organisme_client
        assert facture["total_ht_cents"] == 5997
        assert facture["total_tva_cents"] == 1199
        assert facture["total_ttc_cents"] == 7196
        assert facture["lignes"][0]["total_ht_cents"] == 5997
        assert facture["categorie_operation"] == "prestation_services"
        assert facture["indemnite_recouvrement_cents"] == 4000

    def test_creation_avec_les_champs_optionnels(self, client, admin_headers, organisme_client, doc_tracker):
        facture = creer_brouillon(
            client,
            admin_headers,
            doc_tracker,
            organisme_client,
            date_prestation="2026-10-01",
            date_echeance="2026-10-31",
            categorie_operation="mixte",
            conditions_paiement="Paiement à 30 jours",
            taux_penalites_retard_bp=1500,
            mention_tva="TVA non applicable",
            tva_sur_les_debits=True,
        )

        relue = client.get(f"/factures/{facture['_id']}", headers=admin_headers).json()
        assert relue["date_prestation"] == "2026-10-01"
        assert relue["date_echeance"] == "2026-10-31"
        assert relue["categorie_operation"] == "mixte"
        assert relue["conditions_paiement"] == "Paiement à 30 jours"
        assert relue["taux_penalites_retard_bp"] == 1500
        assert relue["mention_tva"] == "TVA non applicable"
        assert relue["tva_sur_les_debits"] is True

    def test_superadmin_doit_preciser_l_emetteur(
        self, client, superadmin_headers, org_id_str, organisme_client, doc_tracker
    ):
        corps = {"client_id": organisme_client, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps, headers=superadmin_headers).status_code == 400

        facture = creer_brouillon(
            client, superadmin_headers, doc_tracker, organisme_client, emetteur_id=org_id_str
        )
        assert facture["emetteur_id"] == org_id_str

    def test_admin_ne_peut_pas_facturer_pour_un_autre_organisme(
        self, client, admin_headers, org_id_str, organisme_client
    ):
        corps = {
            "client_id": org_id_str,
            "emetteur_id": organisme_client,
            "lignes": [ligne_valide()],
        }
        assert client.post("/factures/", json=corps, headers=admin_headers).status_code == 403

    def test_client_identique_a_l_emetteur_refuse(self, client, admin_headers, org_id_str):
        corps = {"client_id": org_id_str, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps, headers=admin_headers).status_code == 400

    def test_client_inconnu_refuse(self, client, admin_headers):
        corps = {"client_id": str(ObjectId()), "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps, headers=admin_headers).status_code == 400

    def test_corps_invalide_refuse(self, client, admin_headers, organisme_client):
        sans_ligne = {"client_id": organisme_client, "lignes": []}
        assert client.post("/factures/", json=sans_ligne, headers=admin_headers).status_code == 422

        taux_invalide = {"client_id": organisme_client, "lignes": [ligne_valide(taux=1999)]}
        assert client.post("/factures/", json=taux_invalide, headers=admin_headers).status_code == 422

        total_impose = {
            "client_id": organisme_client,
            "lignes": [ligne_valide()],
            "total_ttc_cents": 1,
        }
        assert client.post("/factures/", json=total_impose, headers=admin_headers).status_code == 422

        client_mal_forme = {"client_id": "mon-client", "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=client_mal_forme, headers=admin_headers).status_code == 422

    # ---------- lecture et périmètre ----------

    def test_un_admin_ne_voit_pas_les_factures_d_un_autre_organisme(
        self, client, admin_headers, superadmin_headers, org_id_str, organisme_client, doc_tracker
    ):
        # Facture émise PAR l'organisme client, destinée à l'organisme de test
        facture = creer_brouillon(
            client,
            superadmin_headers,
            doc_tracker,
            org_id_str,
            emetteur_id=organisme_client,
        )

        assert client.get(f"/factures/{facture['_id']}", headers=admin_headers).status_code == 404
        assert client.get(f"/factures/{facture['_id']}", headers=superadmin_headers).status_code == 200

        liste_admin = client.get("/factures/", headers=admin_headers).json()
        identifiants = []
        for element in liste_admin:
            identifiants.append(element["_id"])
        assert facture["_id"] not in identifiants

    def test_la_liste_contient_les_factures_de_l_admin_et_filtre_par_statut(
        self, client, admin_headers, organisme_client, doc_tracker
    ):
        facture = creer_brouillon(client, admin_headers, doc_tracker, organisme_client)

        brouillons = client.get("/factures/?statut=brouillon", headers=admin_headers).json()
        identifiants = []
        for element in brouillons:
            identifiants.append(element["_id"])
        assert facture["_id"] in identifiants

        emises = client.get("/factures/?statut=emise", headers=admin_headers).json()
        identifiants_emises = []
        for element in emises:
            identifiants_emises.append(element["_id"])
        assert facture["_id"] not in identifiants_emises

    def test_parametres_de_liste_invalides_refuses(self, client, admin_headers):
        assert client.get("/factures/?statut=nimporte", headers=admin_headers).status_code == 422
        assert client.get("/factures/?limit=0", headers=admin_headers).status_code == 422
        assert client.get("/factures/?limit=201", headers=admin_headers).status_code == 422

    def test_identifiant_mal_forme_refuse(self, client, admin_headers):
        assert client.get("/factures/pas-un-id", headers=admin_headers).status_code == 400

    # ---------- modification ----------

    def test_modification_recalcule_les_totaux(self, client, admin_headers, organisme_client, doc_tracker):
        facture = creer_brouillon(client, admin_headers, doc_tracker, organisme_client)

        corps = {
            "lignes": [
                ligne_valide("Formation", quantite_centiemes=200, prix=1000, taux=2000),
                ligne_valide("Support", quantite_centiemes=100, prix=500, taux=550),
            ],
            "date_echeance": "2026-11-15",
        }
        reponse = client.patch(f"/factures/{facture['_id']}", json=corps, headers=admin_headers)
        assert reponse.status_code == 200, reponse.text

        donnees = reponse.json()
        assert len(donnees["lignes"]) == 2
        assert donnees["total_ht_cents"] == 2500
        assert donnees["total_tva_cents"] == 428
        assert donnees["total_ttc_cents"] == 2928
        assert donnees["date_echeance"] == "2026-11-15"
        assert donnees["statut"] == "brouillon"

        relue = client.get(f"/factures/{facture['_id']}", headers=admin_headers).json()
        assert relue["total_ttc_cents"] == 2928

    def test_modification_invalide_refusee(self, client, admin_headers, organisme_client, doc_tracker):
        facture = creer_brouillon(client, admin_headers, doc_tracker, organisme_client)
        url = f"/factures/{facture['_id']}"

        assert client.patch(url, json={}, headers=admin_headers).status_code == 422
        assert client.patch(url, json={"statut": "payee"}, headers=admin_headers).status_code == 422
        assert client.patch(url, json={"numero": "F-2026-001"}, headers=admin_headers).status_code == 422
        assert client.patch(url, json={"lignes": []}, headers=admin_headers).status_code == 422

    # ---------- suppression ----------

    def test_suppression_d_un_brouillon(self, client, admin_headers, organisme_client, doc_tracker):
        facture = creer_brouillon(client, admin_headers, doc_tracker, organisme_client)
        url = f"/factures/{facture['_id']}"

        assert client.delete(url, headers=admin_headers).status_code == 204
        assert client.get(url, headers=admin_headers).status_code == 404

    # ---------- une facture émise est immuable ----------

    def test_facture_emise_ni_modifiable_ni_supprimable(
        self, client, admin_headers, org_id_str, organisme_client, doc_tracker, mongo_access
    ):
        resultat = mongo_access.facture_collection.insert_one({
            "type": "facture",
            "statut": "emise",
            "numero": None,
            "emetteur_id": org_id_str,
            "client_id": organisme_client,
        })
        doc_tracker.track("facture", resultat.inserted_id)
        url = f"/factures/{resultat.inserted_id}"

        modification = client.patch(url, json={"mention_tva": "x"}, headers=admin_headers)
        assert modification.status_code == 409

        suppression = client.delete(url, headers=admin_headers)
        assert suppression.status_code == 409

        assert mongo_access.facture_collection.find_one({"_id": resultat.inserted_id}) is not None
