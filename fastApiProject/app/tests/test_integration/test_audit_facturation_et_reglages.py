"""
Journal d'audit : factures et réglages (nécessite la base de test).

Chaque écriture laisse une ligne [AUDIT], en cas de succès comme d'échec, sans montant ni contenu de ligne.

Le logger de l'application ne propage pas vers la racine : la fixture branche la capture de pytest
directement sur les loggers des modules concernés.
"""

import logging
from datetime import datetime, timezone

import pytest
from app.models.facture_model import StatutFacture
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId

ID_DOC_ORGANISME = f"organisme:{ID_ORG_TEST}"

LIGNE = {
    "description": "Formation audit",
    "quantite_centiemes": 300,
    "prix_unitaire_ht_cents": 1999,
    "taux_tva_bp": 2000,
}


@pytest.fixture
def journal_audit(caplog):
    journaux = [
        logging.getLogger("app.api.endpoints.factures"),
        logging.getLogger("app.api.endpoints.reglages"),
        logging.getLogger("app.services.facture_service"),
    ]
    for journal in journaux:
        journal.addHandler(caplog.handler)
    yield caplog
    for journal in journaux:
        journal.removeHandler(caplog.handler)


@pytest.fixture
def reglages_propres(mongo_access):
    """Sauvegarde puis restaure les documents de réglages que les tests modifient."""
    collection = mongo_access.reglages_collection
    identifiants = ["global", "facturation", ID_DOC_ORGANISME]
    sauvegarde = list(collection.find({"_id": {"$in": identifiants}}))
    collection.delete_many({"_id": {"$in": identifiants}})
    yield
    collection.delete_many({"_id": {"$in": identifiants}})
    if sauvegarde:
        collection.insert_many(sauvegarde)


@pytest.fixture
def organisme_client(db_organisme_factory):
    return str(db_organisme_factory(org_code="FACAUD")["_id"])


def _ligne(journal, action, cible=None):
    """Dernière ligne d'audit de l'action (et de la cible, si elle est donnée)."""
    trouvee = None
    for ligne in journal.text.splitlines():
        if f"[AUDIT] {action}" not in ligne:
            continue
        if cible is not None and cible not in ligne:
            continue
        trouvee = ligne
    assert trouvee is not None, f"Aucune trace {action} dans le journal :\n{journal.text}"
    return trouvee


def _creer_brouillon(client, entetes_superadmin, suivi_documents, client_id, emetteur_id):
    reponse = client.post(
        "/factures/",
        json={"client_id": client_id, "emetteur_id": emetteur_id, "lignes": [LIGNE]},
        headers=entetes_superadmin,
    )
    assert reponse.status_code == 201, reponse.text
    facture = reponse.json()
    suivi_documents.suivre_document("facture", facture["_id"])
    return facture


def _passer_en_statut(mongo_access, facture_id, statut):
    mongo_access.facture_collection.update_one(
        {"_id": ObjectId(facture_id)}, {"$set": {"statut": statut.value}}
    )


class TestAuditDesFactures:
    def test_la_creation_d_un_brouillon_est_tracee_une_seule_fois(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents, journal_audit
    ):
        facture = _creer_brouillon(client, entetes_superadmin, suivi_documents, organisme_client, org_id_str)

        ligne = _ligne(journal_audit, "FACTURE_CREATE", facture["_id"])
        assert f"Organisme : {organisme_client}" in ligne
        assert f"emetteur_id={org_id_str}" in ligne
        assert "Résultat : SUCCESS" in ligne
        # Ni montant ni contenu de ligne dans la trace
        assert "1999" not in ligne
        assert "Formation audit" not in ligne
        # L'ancienne ligne libre du service n'existe plus
        assert journal_audit.text.count("[AUDIT] FACTURE_CREATE") == 1
        assert "Brouillon de facture créé" not in journal_audit.text

    def test_la_modification_d_un_brouillon_est_tracee(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents, journal_audit
    ):
        facture = _creer_brouillon(client, entetes_superadmin, suivi_documents, organisme_client, org_id_str)

        reponse = client.patch(
            f"/factures/{facture['_id']}", json={"mention_tva": "TVA non applicable"}, headers=entetes_superadmin
        )
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "FACTURE_UPDATE", facture["_id"])
        assert "fields_changed=mention_tva" in ligne
        assert f"Organisme : {organisme_client}" in ligne
        assert "TVA non applicable" not in ligne

    def test_la_suppression_d_un_brouillon_est_tracee(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents, journal_audit
    ):
        facture = _creer_brouillon(client, entetes_superadmin, suivi_documents, organisme_client, org_id_str)

        reponse = client.delete(f"/factures/{facture['_id']}", headers=entetes_superadmin)
        assert reponse.status_code == 204, reponse.text

        ligne = _ligne(journal_audit, "FACTURE_DELETE", facture["_id"])
        assert "Résultat : SUCCESS" in ligne

    def test_le_marquage_payee_est_trace(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents, mongo_access, journal_audit
    ):
        facture = _creer_brouillon(client, entetes_superadmin, suivi_documents, organisme_client, org_id_str)
        _passer_en_statut(mongo_access, facture["_id"], StatutFacture.EMISE)

        reponse = client.post(f"/factures/{facture['_id']}/marquer-payee", headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "FACTURE_MARK_PAID", facture["_id"])
        assert f"statut={StatutFacture.PAYEE.value}" in ligne
        assert f"Organisme : {organisme_client}" in ligne

    def test_la_creation_d_un_avoir_est_tracee(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents, mongo_access, journal_audit
    ):
        facture = _creer_brouillon(client, entetes_superadmin, suivi_documents, organisme_client, org_id_str)
        _passer_en_statut(mongo_access, facture["_id"], StatutFacture.EMISE)

        reponse = client.post(f"/factures/{facture['_id']}/avoir", headers=entetes_superadmin)
        assert reponse.status_code == 201, reponse.text
        avoir = reponse.json()
        suivi_documents.suivre_document("facture", avoir["_id"])

        ligne = _ligne(journal_audit, "FACTURE_CREDIT_NOTE", avoir["_id"])
        assert f"facture_origine_id={facture['_id']}" in ligne
        assert f"Organisme : {organisme_client}" in ligne

    def test_un_avoir_refuse_sur_un_brouillon_est_trace_comme_echec(
        self, client, entetes_superadmin, org_id_str, organisme_client, suivi_documents, journal_audit
    ):
        facture = _creer_brouillon(client, entetes_superadmin, suivi_documents, organisme_client, org_id_str)

        reponse = client.post(f"/factures/{facture['_id']}/avoir", headers=entetes_superadmin)
        assert reponse.status_code == 409, reponse.text

        ligne = _ligne(journal_audit, "FACTURE_CREDIT_NOTE", facture["_id"])
        assert "Résultat : FAILURE" in ligne

    def test_l_emission_d_une_facture_inconnue_est_tracee_comme_echec(
        self, client, entetes_superadmin, journal_audit
    ):
        inconnue = str(ObjectId())

        reponse = client.post(f"/factures/{inconnue}/emettre", headers=entetes_superadmin)
        assert reponse.status_code >= 400, reponse.text

        ligne = _ligne(journal_audit, "FACTURE_ISSUE", inconnue)
        assert "Résultat : FAILURE" in ligne

    def test_la_generation_d_un_mois_non_termine_est_tracee_comme_echec(
        self, client, entetes_superadmin, journal_audit
    ):
        periode = datetime.now(timezone.utc).strftime("%Y-%m")

        reponse = client.post("/factures/consommation/generer", json={"periode": periode}, headers=entetes_superadmin)
        assert reponse.status_code == 400, reponse.text

        ligne = _ligne(journal_audit, "FACTURE_GENERATE", periode)
        assert "Résultat : FAILURE" in ligne


class TestAuditDesReglages:
    def test_la_modification_des_reglages_globaux_est_tracee(
        self, client, entetes_superadmin, reglages_propres, journal_audit
    ):
        reponse = client.put("/reglages", json={"marge_bp": 2000}, headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "SETTINGS_UPDATE")
        assert "marge_bp=2000" in ligne
        assert "Résultat : SUCCESS" in ligne

    def test_la_definition_de_l_organisme_emetteur_est_tracee(
        self, client, entetes_superadmin, org_id_str, reglages_propres, journal_audit
    ):
        reponse = client.put("/reglages/facturation", json={"emetteur_id": org_id_str}, headers=entetes_superadmin)
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "SETTINGS_BILLING_UPDATE")
        assert f"Organisme : {org_id_str}" in ligne

    def test_la_modification_des_reglages_d_un_organisme_est_tracee(
        self, client, entetes_superadmin, org_id_str, reglages_propres, journal_audit
    ):
        reponse = client.put(
            f"/reglages/organismes/{org_id_str}", json={"plafond_organisme_centimes": 500}, headers=entetes_superadmin
        )
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "SETTINGS_ORG_UPDATE", org_id_str)
        assert "plafond_organisme_centimes=500" in ligne
        assert f"Organisme : {org_id_str}" in ligne

    def test_un_reglage_refuse_est_trace_comme_echec(
        self, client, entetes_superadmin, reglages_propres, journal_audit
    ):
        inconnu = str(ObjectId())

        reponse = client.put("/reglages/facturation", json={"emetteur_id": inconnu}, headers=entetes_superadmin)
        assert reponse.status_code >= 400, reponse.text

        ligne = _ligne(journal_audit, "SETTINGS_BILLING_UPDATE")
        assert "Résultat : FAILURE" in ligne
