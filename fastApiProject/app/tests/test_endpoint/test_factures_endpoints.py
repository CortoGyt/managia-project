"""Tests d'endpoint des brouillons de facture (/factures).

Fixtures du dépôt utilisées : client, tokens_de_connexion, org_id_str, suivi_documents, mongo_access.
Chaque test ne touche que les documents qu'il crée lui-même : les factures sont suivies
par suivi_documents, et l'organisme client créé pour les tests est supprimé à la fin.
"""

import os
import re
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from app.crud.facture_pdf_crud import FacturePdfCRUD
from app.services import facture_service as module_facture_service
from app.utils.id_utils import vers_object_id
from bson import ObjectId


def ligne_valide(description="Formation Python", quantite_centiemes=300, prix=1999, taux=2000):
    return {
        "description": description,
        "quantite_centiemes": quantite_centiemes,
        "prix_unitaire_ht_cents": prix,
        "taux_tva_bp": taux,
    }


@pytest.fixture(autouse=True)
def nettoyer_les_pdf_archives(suivi_documents):
    """Les émissions archivent un PDF dans GridFS : on supprime ceux des factures de CE test."""
    yield
    archives = FacturePdfCRUD()
    for facture_id in suivi_documents.tracked_docs.get("facture", []):
        for fichier in archives.fs.find({"metadata.facture_id": str(facture_id)}):
            archives.fs.delete(fichier._id)


@pytest.fixture
def transactions_requises(tokens_de_connexion):
    """L'émission s'exécute dans une transaction MongoDB : sans replica set elle répond 503
    (comportement voulu). Hors CI, ces tests sont alors ignorés ; dans la CI,
    REQUIRE_TRANSACTIONS=1 fait échouer la suite avant d'arriver ici."""
    if os.environ.get("DISABLE_TRANSACTIONS") == "1":
        pytest.skip("Transactions indisponibles (replica set non prêt)")


@pytest.fixture
def entetes_superadmin(tokens_de_connexion):
    return {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}


@pytest.fixture
def entetes_admin(tokens_de_connexion):
    return {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}


@pytest.fixture
def formateur_headers(tokens_de_connexion):
    return {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}


@pytest.fixture
def organisme_client(client, entetes_superadmin, suivi_documents, mongo_access):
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
    reponse = client.post("/organismes/", json=donnees, headers=entetes_superadmin)
    assert reponse.status_code in [200, 201], reponse.text

    organisme_id = reponse.json().get("_id") or reponse.json().get("id")
    suivi_documents.suivre_document("organismes", organisme_id)
    preference = mongo_access.preference_collection.find_one(
        {"organism_id": vers_object_id(organisme_id)}
    )
    if preference:
        suivi_documents.suivre_document("preference", preference["_id"])
    return organisme_id


def creer_brouillon_de_test(client, headers, suivi_documents, client_id, **surcharges):
    corps = {"client_id": client_id, "lignes": [ligne_valide()]}
    corps.update(surcharges)
    reponse = client.post("/factures/", json=corps, headers=headers)
    assert reponse.status_code == 201, reponse.text
    donnees = reponse.json()
    suivi_documents.suivre_document("facture", donnees["_id"])
    return donnees


def passer_en_statut(mongo_access, facture_id, statut):
    """Simule une émission sans la jouer (elle exigerait des organismes complets et une transaction)."""
    mongo_access.facture_collection.update_one(
        {"_id": ObjectId(facture_id)}, {"$set": {"statut": statut}}
    )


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

    def test_l_admin_ne_peut_rien_ecrire(self, client, entetes_admin, organisme_client):
        identifiant = str(ObjectId())
        corps = {"client_id": organisme_client, "lignes": [ligne_valide()]}

        assert client.post("/factures/", json=corps, headers=entetes_admin).status_code == 403
        assert client.patch(
            f"/factures/{identifiant}", json={"mention_tva": "x"}, headers=entetes_admin
        ).status_code == 403
        assert client.delete(f"/factures/{identifiant}", headers=entetes_admin).status_code == 403
        assert client.post(f"/factures/{identifiant}/avoir", headers=entetes_admin).status_code == 403
        assert client.post(f"/factures/{identifiant}/emettre", headers=entetes_admin).status_code == 403
        assert client.post(
            f"/factures/{identifiant}/marquer-payee", headers=entetes_admin
        ).status_code == 403

    def test_sans_authentification_est_refuse(self, client, organisme_client):
        corps = {"client_id": organisme_client, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps).status_code == 401
        assert client.get("/factures/").status_code == 401

    # ---------- création ----------

    def test_superadmin_cree_un_brouillon(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )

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

    def test_creation_avec_les_champs_optionnels(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client,
            entetes_superadmin,
            suivi_documents,
            organisme_client,
            emetteur_id=org_id_str,
            date_prestation="2026-10-01",
            date_echeance="2026-10-31",
            categorie_operation="mixte",
            conditions_paiement="Paiement à 30 jours",
            taux_penalites_retard_bp=1500,
            mention_tva="TVA non applicable",
            tva_sur_les_debits=True,
        )

        relue = client.get(f"/factures/{facture['_id']}", headers=entetes_superadmin).json()
        assert relue["date_prestation"] == "2026-10-01"
        assert relue["date_echeance"] == "2026-10-31"
        assert relue["categorie_operation"] == "mixte"
        assert relue["conditions_paiement"] == "Paiement à 30 jours"
        assert relue["taux_penalites_retard_bp"] == 1500
        assert relue["mention_tva"] == "TVA non applicable"
        assert relue["tva_sur_les_debits"] is True

    def test_l_emetteur_est_obligatoire(self, client, entetes_superadmin, organisme_client):
        corps = {"client_id": organisme_client, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps, headers=entetes_superadmin).status_code == 400

    def test_client_identique_a_l_emetteur_refuse(self, client, entetes_superadmin, org_id_str):
        corps = {"client_id": org_id_str, "emetteur_id": org_id_str, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps, headers=entetes_superadmin).status_code == 400

    def test_client_inconnu_refuse(self, client, entetes_superadmin, org_id_str):
        corps = {"client_id": str(ObjectId()), "emetteur_id": org_id_str, "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=corps, headers=entetes_superadmin).status_code == 400

    def test_corps_invalide_refuse(self, client, entetes_superadmin, organisme_client):
        sans_ligne = {"client_id": organisme_client, "lignes": []}
        assert client.post("/factures/", json=sans_ligne, headers=entetes_superadmin).status_code == 422

        taux_invalide = {"client_id": organisme_client, "lignes": [ligne_valide(taux=1999)]}
        assert client.post("/factures/", json=taux_invalide, headers=entetes_superadmin).status_code == 422

        total_impose = {
            "client_id": organisme_client,
            "lignes": [ligne_valide()],
            "total_ttc_cents": 1,
        }
        assert client.post("/factures/", json=total_impose, headers=entetes_superadmin).status_code == 422

        client_mal_forme = {"client_id": "mon-client", "lignes": [ligne_valide()]}
        assert client.post("/factures/", json=client_mal_forme, headers=entetes_superadmin).status_code == 422

    # ---------- lecture et périmètre ----------

    def test_un_admin_ne_voit_que_les_documents_emis_adresses_a_son_organisme(
        self, client, entetes_admin, entetes_superadmin, org_id_str, organisme_client, suivi_documents, mongo_access
    ):
        # org_id_str est l'organisme de l'Admin de test
        recue = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, org_id_str, emetteur_id=organisme_client
        )
        brouillon = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, org_id_str, emetteur_id=organisme_client
        )
        envoyee = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )
        passer_en_statut(mongo_access, recue["_id"], "emise")
        passer_en_statut(mongo_access, envoyee["_id"], "emise")

        assert client.get(f"/factures/{recue['_id']}", headers=entetes_admin).status_code == 200
        assert client.get(f"/factures/{brouillon['_id']}", headers=entetes_admin).status_code == 404
        assert client.get(f"/factures/{envoyee['_id']}", headers=entetes_admin).status_code == 404

        identifiants = []
        for element in client.get("/factures/", headers=entetes_admin).json():
            identifiants.append(element["_id"])
        assert recue["_id"] in identifiants
        assert brouillon["_id"] not in identifiants
        assert envoyee["_id"] not in identifiants

        assert client.get("/factures/?statut=brouillon", headers=entetes_admin).json() == []
        assert client.get(f"/factures/{recue['_id']}", headers=entetes_superadmin).status_code == 200

    def test_la_liste_contient_les_brouillons_et_filtre_par_statut(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )

        brouillons = client.get("/factures/?statut=brouillon", headers=entetes_superadmin).json()
        identifiants = []
        for element in brouillons:
            identifiants.append(element["_id"])
        assert facture["_id"] in identifiants

        emises = client.get("/factures/?statut=emise", headers=entetes_superadmin).json()
        identifiants_emises = []
        for element in emises:
            identifiants_emises.append(element["_id"])
        assert facture["_id"] not in identifiants_emises

    def test_parametres_de_liste_invalides_refuses(self, client, entetes_admin):
        assert client.get("/factures/?statut=nimporte", headers=entetes_admin).status_code == 422
        assert client.get("/factures/?limit=0", headers=entetes_admin).status_code == 422
        assert client.get("/factures/?limit=201", headers=entetes_admin).status_code == 422

    def test_identifiant_mal_forme_refuse(self, client, entetes_admin):
        assert client.get("/factures/pas-un-id", headers=entetes_admin).status_code == 400

    # ---------- modification ----------

    def test_modification_recalcule_les_totaux(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )

        corps = {
            "lignes": [
                ligne_valide("Formation", quantite_centiemes=200, prix=1000, taux=2000),
                ligne_valide("Support", quantite_centiemes=100, prix=500, taux=550),
            ],
            "date_echeance": "2026-11-15",
        }
        reponse = client.patch(f"/factures/{facture['_id']}", json=corps, headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text

        donnees = reponse.json()
        assert len(donnees["lignes"]) == 2
        assert donnees["total_ht_cents"] == 2500
        assert donnees["total_tva_cents"] == 428
        assert donnees["total_ttc_cents"] == 2928
        assert donnees["date_echeance"] == "2026-11-15"
        assert donnees["statut"] == "brouillon"

        relue = client.get(f"/factures/{facture['_id']}", headers=entetes_superadmin).json()
        assert relue["total_ttc_cents"] == 2928

    def test_modification_invalide_refusee(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )
        url = f"/factures/{facture['_id']}"

        assert client.patch(url, json={}, headers=entetes_superadmin).status_code == 422
        assert client.patch(url, json={"statut": "payee"}, headers=entetes_superadmin).status_code == 422
        assert client.patch(url, json={"numero": "F-2026-001"}, headers=entetes_superadmin).status_code == 422
        assert client.patch(url, json={"lignes": []}, headers=entetes_superadmin).status_code == 422

    # ---------- suppression ----------

    def test_suppression_d_un_brouillon(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )
        url = f"/factures/{facture['_id']}"

        assert client.delete(url, headers=entetes_superadmin).status_code == 204
        assert client.get(url, headers=entetes_superadmin).status_code == 404

    # ---------- une facture émise est immuable ----------


# ---------------------------------------------------------------------------
# Émission
# ---------------------------------------------------------------------------

def creer_organisme_complet(client, headers, suivi_documents, mongo_access, emetteur):
    """Crée un organisme avec les informations légales nécessaires à l'émission."""
    suffixe = uuid.uuid4().hex[:6].upper()
    donnees = {
        "nom": f"Organisme {'emetteur' if emetteur else 'client'} {suffixe}",
        "adresse": "1 rue de l'Emission",
        "ville": "Rennes" if emetteur else "Nantes",
        "code_postal": "35000" if emetteur else "44000",
        "contact": f"emission.{suffixe.lower()}@test.com",
        "org_code": f"EMI{suffixe}",
        "pays": "FR",
    }
    if emetteur:
        donnees.update({
            "siren": "443061841",
            "siret": "44306184100047",
            "forme_juridique": "SAS",
            "tva_intracom": "FR00443061841",
            "iban": "FR7630006000011234567890189",
            "bic": "AGRIFRPP",
        })
    else:
        donnees["siren"] = "552032534"

    reponse = client.post("/organismes/", json=donnees, headers=headers)
    assert reponse.status_code in [200, 201], reponse.text

    organisme_id = reponse.json().get("_id") or reponse.json().get("id")
    suivi_documents.suivre_document("organismes", organisme_id)
    preference = mongo_access.preference_collection.find_one(
        {"organism_id": vers_object_id(organisme_id)}
    )
    if preference:
        suivi_documents.suivre_document("preference", preference["_id"])
    return organisme_id


CHAMPS_FACTURE_PRETE = {
    "date_prestation": "2026-09-15",
    "date_echeance": "2099-12-31",
    "conditions_paiement": "Paiement à 30 jours",
    "taux_penalites_retard_bp": 1500,
}


@pytest.fixture
def organismes_complets(client, entetes_superadmin, suivi_documents, mongo_access):
    """Un émetteur et un client complets, dédiés au test."""
    emetteur_id = creer_organisme_complet(client, entetes_superadmin, suivi_documents, mongo_access, True)
    client_id = creer_organisme_complet(client, entetes_superadmin, suivi_documents, mongo_access, False)
    return emetteur_id, client_id


@pytest.mark.usefixtures("transactions_requises")
class TestFacturesEmission:

    def test_emission_refusee_tant_que_l_organisme_n_est_pas_complet(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        # L'organisme de test (émetteur) n'a pas de SIREN, de SIRET ni de forme juridique
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client,
            emetteur_id=org_id_str, **CHAMPS_FACTURE_PRETE,
        )

        reponse = client.post(f"/factures/{facture['_id']}/emettre", headers=entetes_superadmin)

        assert reponse.status_code == 400
        assert "SIREN" in reponse.text
        assert "SuperAdmin" in reponse.text

        relue = client.get(f"/factures/{facture['_id']}", headers=entetes_superadmin).json()
        assert relue["statut"] == "brouillon"
        assert relue["numero"] is None

    def test_emission_complete(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client,
            entetes_superadmin,
            suivi_documents,
            client_id,
            emetteur_id=emetteur_id,
            **CHAMPS_FACTURE_PRETE,
        )

        reponse = client.post(f"/factures/{facture['_id']}/emettre", headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text

        emise = reponse.json()
        assert emise["statut"] == "emise"
        assert re.match(r"^F-\d{4}-\d{3,}$", emise["numero"])
        assert emise["date_emission"] == datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
        assert emise["emetteur"]["siren"] == "443061841"
        assert emise["emetteur"]["iban"] == "FR7630006000011234567890189"
        assert emise["client"]["siren"] == "552032534"
        assert emise["client"].get("iban") is None
        assert emise["total_ttc_cents"] == 7196

        relue = client.get(f"/factures/{facture['_id']}", headers=entetes_superadmin).json()
        assert relue["numero"] == emise["numero"]

    def test_une_facture_emise_est_immuable(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id,
            emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE,
        )
        url = f"/factures/{facture['_id']}"
        assert client.post(f"{url}/emettre", headers=entetes_superadmin).status_code == 200

        assert client.post(f"{url}/emettre", headers=entetes_superadmin).status_code == 409
        assert client.patch(url, json={"mention_tva": "x"}, headers=entetes_superadmin).status_code == 409
        assert client.delete(url, headers=entetes_superadmin).status_code == 409

    def test_les_numeros_se_suivent(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        sequences = []
        for _ in range(2):
            facture = creer_brouillon_de_test(
                client, entetes_superadmin, suivi_documents, client_id,
                emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE,
            )
            reponse = client.post(f"/factures/{facture['_id']}/emettre", headers=entetes_superadmin)
            assert reponse.status_code == 200, reponse.text
            sequences.append(int(reponse.json()["numero"].split("-")[-1]))

        assert sequences[1] == sequences[0] + 1

    def test_le_snapshot_ne_change_pas_quand_l_organisme_est_modifie(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id,
            emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE,
        )
        url = f"/factures/{facture['_id']}"
        assert client.post(f"{url}/emettre", headers=entetes_superadmin).status_code == 200

        modification = client.put(
            f"/organismes/{emetteur_id}", json={"ville": "Ville modifiée"}, headers=entetes_superadmin
        )
        assert modification.status_code == 200

        relue = client.get(url, headers=entetes_superadmin).json()
        assert relue["emetteur"]["ville"] == "Rennes"

    def test_roles_pour_l_emission(
        self, client, entetes_admin, formateur_headers, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id,
            emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE,
        )
        url = f"/factures/{facture['_id']}/emettre"

        # L'émission est réservée au SuperAdmin
        assert client.post(url, headers=entetes_admin).status_code == 403
        assert client.post(url, headers=formateur_headers).status_code == 403
        assert client.post(url).status_code == 401

    # ---------- plafond des avoirs ----------

    def _facture_emise(self, client, entetes, suivi_documents, organismes_complets):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes, suivi_documents, client_id, emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE
        )
        assert client.post(f"/factures/{facture['_id']}/emettre", headers=entetes).status_code == 200
        return facture["_id"]

    def _brouillon_d_avoir(self, client, entetes, suivi_documents, facture_id, quantite_centiemes=None):
        reponse = client.post(f"/factures/{facture_id}/avoir", headers=entetes)
        assert reponse.status_code == 201, reponse.text
        avoir_id = reponse.json()["_id"]
        suivi_documents.suivre_document("facture", avoir_id)
        if quantite_centiemes is not None:
            modifie = client.patch(
                f"/factures/{avoir_id}",
                json={"lignes": [ligne_valide(quantite_centiemes=quantite_centiemes)]},
                headers=entetes,
            )
            assert modifie.status_code == 200, modifie.text
        return avoir_id

    def test_un_second_avoir_total_est_refuse(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        facture_id = self._facture_emise(client, entetes_superadmin, suivi_documents, organismes_complets)
        premier = self._brouillon_d_avoir(client, entetes_superadmin, suivi_documents, facture_id)
        assert client.post(f"/factures/{premier}/emettre", headers=entetes_superadmin).status_code == 200

        second = self._brouillon_d_avoir(client, entetes_superadmin, suivi_documents, facture_id)
        refus = client.post(f"/factures/{second}/emettre", headers=entetes_superadmin)

        assert refus.status_code == 400, refus.text
        assert "dépasserait" in refus.text
        assert "Reste à créditer : 0,00" in refus.text
        # Refusé : le second avoir reste un brouillon, sans numéro
        relu = client.get(f"/factures/{second}", headers=entetes_superadmin).json()
        assert relu["statut"] == "brouillon"
        assert relu["numero"] is None

    def test_des_avoirs_partiels_jusqu_au_total_exact_puis_refus(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        # Facture : 3 x 19,99 EUR HT ; avoirs de 1 puis 2 unités = le total exact, accepté
        facture_id = self._facture_emise(client, entetes_superadmin, suivi_documents, organismes_complets)
        un = self._brouillon_d_avoir(client, entetes_superadmin, suivi_documents, facture_id, quantite_centiemes=100)
        deux = self._brouillon_d_avoir(client, entetes_superadmin, suivi_documents, facture_id, quantite_centiemes=200)
        assert client.post(f"/factures/{un}/emettre", headers=entetes_superadmin).status_code == 200
        assert client.post(f"/factures/{deux}/emettre", headers=entetes_superadmin).status_code == 200

        # Une unité de plus dépasserait la facture
        trois = self._brouillon_d_avoir(client, entetes_superadmin, suivi_documents, facture_id, quantite_centiemes=100)
        refus = client.post(f"/factures/{trois}/emettre", headers=entetes_superadmin)
        assert refus.status_code == 400, refus.text
        assert "dépasserait" in refus.text


@pytest.mark.skipif(
    module_facture_service.generer_pdf is None,
    reason="WeasyPrint indisponible (bibliothèques système manquantes)",
)
class TestFacturesPdf:

    def test_pdf_d_un_brouillon(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )

        reponse = client.get(f"/factures/{facture['_id']}/pdf", headers=entetes_superadmin)

        assert reponse.status_code == 200, reponse.text
        assert reponse.headers["content-type"] == "application/pdf"
        assert reponse.content.startswith(b"%PDF")
        assert f"brouillon-{facture['_id']}.pdf" in reponse.headers["content-disposition"]
        assert reponse.headers["cache-control"] == "private, no-store"

    @pytest.mark.usefixtures("transactions_requises")
    def test_pdf_d_une_facture_emise_est_archive_et_identique(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id,
            emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE,
        )
        emise = client.post(f"/factures/{facture['_id']}/emettre", headers=entetes_superadmin).json()

        premier = client.get(f"/factures/{facture['_id']}/pdf", headers=entetes_superadmin)
        second = client.get(f"/factures/{facture['_id']}/pdf", headers=entetes_superadmin)

        assert premier.status_code == 200, premier.text
        assert premier.content.startswith(b"%PDF")
        assert emise["numero"] in premier.headers["content-disposition"]
        # Un PDF régénéré aurait une date de création différente : l'égalité prouve que c'est l'archive
        assert premier.content == second.content

    def test_roles_et_perimetre_pour_le_pdf(
        self, client, entetes_admin, formateur_headers, entetes_superadmin,
        organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id,
            emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE,
        )
        url = f"/factures/{facture['_id']}/pdf"

        assert client.get(url, headers=entetes_admin).status_code == 404
        assert client.get(url, headers=formateur_headers).status_code == 403
        assert client.get(url).status_code == 401
        assert client.get("/factures/pas-un-id/pdf", headers=entetes_admin).status_code == 400


class TestSuppressionOrganismeAvecFactures:
    """Un organisme référencé par une facture ne peut pas être supprimé : MongoDB ne vérifie pas les références.

    Seuls les organismes créés par les tests sont supprimés : jamais l'organisme de test partagé (org_id_str).
    """

    def test_un_brouillon_empeche_la_suppression_du_client(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        creer_brouillon_de_test(client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str)

        reponse = client.delete(f"/organismes/{organisme_client}", headers=entetes_superadmin)

        assert reponse.status_code == 409, reponse.text
        assert "brouillon" in reponse.text
        assert client.get(f"/organismes/{organisme_client}", headers=entetes_superadmin).status_code == 200

    def test_la_suppression_redevient_possible_sans_brouillon(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents
    ):
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, organisme_client, emetteur_id=org_id_str
        )
        assert client.delete(f"/organismes/{organisme_client}", headers=entetes_superadmin).status_code == 409

        assert client.delete(f"/factures/{facture['_id']}", headers=entetes_superadmin).status_code == 204

        assert client.delete(f"/organismes/{organisme_client}", headers=entetes_superadmin).status_code in [200, 204]
        assert client.get(f"/organismes/{organisme_client}", headers=entetes_superadmin).status_code == 404

    def test_un_brouillon_empeche_aussi_la_suppression_de_l_emetteur(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id, emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE
        )

        assert client.delete(f"/organismes/{emetteur_id}", headers=entetes_superadmin).status_code == 409
        assert client.delete(f"/organismes/{client_id}", headers=entetes_superadmin).status_code == 409
        assert client.get(f"/organismes/{emetteur_id}", headers=entetes_superadmin).status_code == 200
        assert client.get(f"/organismes/{client_id}", headers=entetes_superadmin).status_code == 200

    @pytest.mark.usefixtures("transactions_requises")
    def test_une_facture_emise_interdit_definitivement_la_suppression(
        self, client, entetes_superadmin, organismes_complets, suivi_documents
    ):
        emetteur_id, client_id = organismes_complets
        facture = creer_brouillon_de_test(
            client, entetes_superadmin, suivi_documents, client_id, emetteur_id=emetteur_id, **CHAMPS_FACTURE_PRETE
        )
        url = f"/factures/{facture['_id']}"
        assert client.post(f"{url}/emettre", headers=entetes_superadmin).status_code == 200

        pour_l_emetteur = client.delete(f"/organismes/{emetteur_id}", headers=entetes_superadmin)
        pour_le_client = client.delete(f"/organismes/{client_id}", headers=entetes_superadmin)

        assert pour_l_emetteur.status_code == 409, pour_l_emetteur.text
        assert pour_le_client.status_code == 409, pour_le_client.text
        assert "émise" in pour_l_emetteur.text
        # La facture émise n'est pas supprimable : l'organisme ne l'est donc jamais
        assert client.delete(url, headers=entetes_superadmin).status_code == 409
        assert client.get(f"/organismes/{emetteur_id}", headers=entetes_superadmin).status_code == 200
