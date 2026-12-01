"""Tests d'intégration de l'émission sur un vrai MongoDB en replica set.

Ces tests valident ce qu'aucun test avec faux CRUD ne peut prouver : l'atomicité de la
transaction, l'absence de doublon et de trou dans les numéros sous charge, et l'index unique.

Chaque test crée ses propres organismes et factures et les supprime à la fin (suivi_documents).
Le compteur de l'année est partagé : les tests raisonnent sur sa variation, jamais sur sa
valeur absolue.
"""

import hashlib
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from app.core.exceptions import AppException
from app.crud.counter_crud import CounterCRUD
from app.models.facture_model import FactureCreate
from app.services import facture_service as module_facture_service
from app.services.facture_service import FactureService
from app.utils.facture.numerotation import analyser_numero, cle_compteur
from app.utils.timezone_utils import heure_actuelle_paris
from bson import ObjectId
from pymongo.errors import DuplicateKeyError


def _sauter_si_transactions_indisponibles():
    if os.environ.get("DISABLE_TRANSACTIONS") == "1":
        pytest.skip("Transactions indisponibles (replica set non prêt)")


def _creer_organisme(mongo_access, suivi_documents, emetteur):
    suffixe = uuid.uuid4().hex[:6].upper()
    document = {
        "nom": f"Integration {'emetteur' if emetteur else 'client'} {suffixe}",
        "adresse": "1 rue de l'Integration",
        "ville": "Rennes",
        "code_postal": "35000",
        "contact": f"integration.{suffixe.lower()}@test.com",
        "org_code": f"INT{suffixe}",
        "pays": "FR",
        "siren": "443061841" if emetteur else "552032534",
        "created_at": datetime.now(timezone.utc),
    }
    if emetteur:
        document.update({
            "siret": "44306184100047",
            "forme_juridique": "SAS",
            "tva_intracom": "FR00443061841",
        })
    resultat = mongo_access.organismes_collection.insert_one(document)
    suivi_documents.suivre_document("organismes", resultat.inserted_id)
    return str(resultat.inserted_id)


@pytest.fixture
def decor(mongo_access, suivi_documents):
    _sauter_si_transactions_indisponibles()

    service = FactureService()
    compteur = CounterCRUD()
    emetteur_id = _creer_organisme(mongo_access, suivi_documents, True)
    client_id = _creer_organisme(mongo_access, suivi_documents, False)
    super_admin = SimpleNamespace(
        email="integration.superadmin@test.local", roles=["SuperAdmin"], organism_id=None
    )

    factures_creees = []

    def creer_brouillon_de_test(date_echeance="2099-12-31"):
        brouillon = service.creer_brouillon(
            FactureCreate(
                client_id=client_id,
                emetteur_id=emetteur_id,
                lignes=[{
                    "description": "Formation",
                    "quantite_centiemes": 100,
                    "prix_unitaire_ht_cents": 10000,
                    "taux_tva_bp": 2000,
                }],
                date_prestation="2026-09-15",
                date_echeance=date_echeance,
                conditions_paiement="Paiement à 30 jours",
                taux_penalites_retard_bp=1500,
            ),
            super_admin,
        )
        suivi_documents.suivre_document("facture", ObjectId(brouillon["_id"]))
        factures_creees.append(brouillon["_id"])
        return brouillon["_id"]

    def valeur_du_compteur():
        return compteur.obtenir_valeur(cle_compteur("facture", heure_actuelle_paris().year))

    yield SimpleNamespace(
        service=service,
        super_admin=super_admin,
        creer_brouillon_de_test=creer_brouillon_de_test,
        valeur_du_compteur=valeur_du_compteur,
        mongo_access=mongo_access,
        pdf_crud=service.pdf_crud,
    )

    # Les émissions archivent un PDF dans GridFS : on supprime ceux de CE test
    for facture_id in factures_creees:
        for fichier in service.pdf_crud.fs.find({"metadata.facture_id": facture_id}):
            service.pdf_crud.fs.delete(fichier._id)


def _emettre_en_parallele(service, identifiants, utilisateur):
    """Lance une émission par identifiant, toutes en même temps. Renvoie ("ok", facture) ou
    ("erreur", exception) pour chacune."""
    resultats = []
    with ThreadPoolExecutor(max_workers=len(identifiants)) as executeur:
        futurs = []
        for identifiant in identifiants:
            futurs.append(executeur.submit(service.emettre, identifiant, utilisateur))
        for futur in futurs:
            try:
                resultats.append(("ok", futur.result()))
            except AppException as erreur:
                resultats.append(("erreur", erreur))
    return resultats


@pytest.mark.integration
class TestEmissionIntegration:

    def test_une_emission_prend_le_numero_suivant(self, decor):
        avant = decor.valeur_du_compteur()
        identifiant = decor.creer_brouillon_de_test()

        emise = decor.service.emettre(identifiant, decor.super_admin)

        assert emise["statut"] == "emise"
        type_document, annee, sequence = analyser_numero(emise["numero"])
        assert type_document == "facture"
        assert annee == heure_actuelle_paris().year
        assert sequence == avant + 1
        assert decor.valeur_du_compteur() == avant + 1

    def test_la_premiere_emission_d_une_annee_fonctionne_quand_le_compteur_n_existe_pas(
        self, decor, monkeypatch
    ):
        """Non-régression : le compteur est créé AVANT la transaction. Créé pendant qu'elle est
        ouverte, il serait invisible dans son instantané ('Compteur introuvable').

        On travaille sur une année fictive (2998) dont le compteur n'existe pas, et on le
        supprime avant et après : aucun compteur réel n'est touché."""
        compteurs = decor.mongo_access.compteurs_collection
        cles = ["facture-2998", "facture-2999"]
        monkeypatch.setattr(
            "app.services.facture_service.heure_actuelle_paris",
            lambda: datetime(2998, 6, 1, 10, 0, tzinfo=ZoneInfo("Europe/Paris")),
        )
        compteurs.delete_many({"_id": {"$in": cles}})
        try:
            identifiant = decor.creer_brouillon_de_test(date_echeance="2999-12-31")
            assert compteurs.find_one({"_id": "facture-2998"}) is None

            emise = decor.service.emettre(identifiant, decor.super_admin)

            assert emise["numero"] == "F-2998-001"
            assert compteurs.find_one({"_id": "facture-2998"})["seq"] == 1
        finally:
            compteurs.delete_many({"_id": {"$in": cles}})

    def test_huit_emissions_simultanees_donnent_huit_numeros_consecutifs(self, decor):
        avant = decor.valeur_du_compteur()
        identifiants = []
        for _ in range(8):
            identifiants.append(decor.creer_brouillon_de_test())

        resultats = _emettre_en_parallele(decor.service, identifiants, decor.super_admin)

        sequences = []
        for statut, valeur in resultats:
            assert statut == "ok", f"émission en échec : {valeur}"
            sequences.append(analyser_numero(valeur["numero"])[2])

        assert sorted(sequences) == list(range(avant + 1, avant + 9))
        assert decor.valeur_du_compteur() == avant + 8

        for identifiant in identifiants:
            document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
            assert document["statut"] == "emise"

    def test_six_emissions_simultanees_de_la_meme_facture_n_en_emettent_qu_une(self, decor):
        avant = decor.valeur_du_compteur()
        identifiant = decor.creer_brouillon_de_test()

        resultats = _emettre_en_parallele(decor.service, [identifiant] * 6, decor.super_admin)

        reussites = []
        echecs = []
        for statut, valeur in resultats:
            if statut == "ok":
                reussites.append(valeur)
            else:
                echecs.append(valeur)

        assert len(reussites) == 1
        assert len(echecs) == 5
        for erreur in echecs:
            assert erreur.status_code == 409

        assert decor.valeur_du_compteur() == avant + 1
        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        assert document["numero"] == reussites[0]["numero"]

    def test_une_panne_apres_la_prise_du_numero_ne_consomme_aucun_numero(self, decor):
        avant = decor.valeur_du_compteur()
        identifiant = decor.creer_brouillon_de_test()

        def panne(*arguments, **options):
            raise RuntimeError("panne simulée après la prise du numéro")

        decor.service.crud.emettre_brouillon = panne
        with pytest.raises(RuntimeError):
            decor.service.emettre(identifiant, decor.super_admin)

        # Le compteur a été incrémenté DANS la transaction, qui est annulée : rien n'est consommé
        assert decor.valeur_du_compteur() == avant
        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        assert document["statut"] == "brouillon"
        assert document["numero"] is None

    def test_une_verification_qui_echoue_ne_consomme_aucun_numero(self, decor):
        avant = decor.valeur_du_compteur()
        identifiant = decor.creer_brouillon_de_test()
        decor.mongo_access.facture_collection.update_one(
            {"_id": ObjectId(identifiant)}, {"$set": {"conditions_paiement": None}}
        )

        with pytest.raises(AppException) as erreur:
            decor.service.emettre(identifiant, decor.super_admin)

        assert erreur.value.status_code == 400
        assert decor.valeur_du_compteur() == avant


@pytest.mark.integration
class TestIndexUniqueSurLeNumero:

    def test_deux_factures_ne_peuvent_pas_avoir_le_meme_numero(self, mongo_access, suivi_documents):
        # Les index sont créés par creer_index() au démarrage d'une session de tests complète :
        # lancé seul, ce fichier ne passerait pas par là. On les (re)crée, l'opération est idempotente.
        mongo_access.creer_index()
        collection = mongo_access.facture_collection
        numero = f"F-2999-{uuid.uuid4().int % 9000 + 1000}"
        try:
            premier = collection.insert_one({"numero": numero, "statut": "emise"})
            suivi_documents.suivre_document("facture", premier.inserted_id)

            with pytest.raises(DuplicateKeyError):
                collection.insert_one({"numero": numero, "statut": "emise"})
        finally:
            collection.delete_many({"numero": numero})

    def test_plusieurs_brouillons_sans_numero_peuvent_coexister(self, mongo_access, suivi_documents):
        mongo_access.creer_index()
        collection = mongo_access.facture_collection
        premier = collection.insert_one({"numero": None, "statut": "brouillon", "marqueur": "test-index"})
        deuxieme = collection.insert_one({"numero": None, "statut": "brouillon", "marqueur": "test-index"})
        suivi_documents.suivre_document("facture", premier.inserted_id)
        suivi_documents.suivre_document("facture", deuxieme.inserted_id)

        assert collection.count_documents({"marqueur": "test-index"}) == 2


@pytest.mark.integration
class TestPreparationDesCompteurs:

    def test_ensure_exists_cree_le_compteur_a_zero(self, mongo_access):
        compteur = CounterCRUD()
        cle = f"test-compteur-{uuid.uuid4().hex}"
        try:
            assert compteur.db.find_one({"_id": cle}) is None
            compteur.assurer_existence(cle)
            assert compteur.db.find_one({"_id": cle})["seq"] == 0
            assert compteur.obtenir_valeur_suivante(cle) == 1
        finally:
            compteur.db.delete_one({"_id": cle})

    def test_ensure_exists_ne_remet_jamais_un_compteur_a_zero(self, mongo_access):
        compteur = CounterCRUD()
        cle = f"test-compteur-{uuid.uuid4().hex}"
        try:
            compteur.obtenir_valeur_suivante(cle)
            compteur.obtenir_valeur_suivante(cle)
            compteur.assurer_existence(cle)
            assert compteur.obtenir_valeur(cle) == 2
        finally:
            compteur.db.delete_one({"_id": cle})


@pytest.mark.integration
class TestArchivagePdfIntegration:
    """Archivage des PDF dans GridFS sur un vrai MongoDB. Ignorés si WeasyPrint est indisponible."""

    @pytest.fixture(autouse=True)
    def _weasyprint_disponible(self):
        if module_facture_service.generer_pdf is None:
            pytest.skip("WeasyPrint indisponible (bibliothèques système manquantes)")

    def test_l_emission_archive_le_pdf_dans_gridfs(self, decor):
        identifiant = decor.creer_brouillon_de_test()

        emise = decor.service.emettre(identifiant, decor.super_admin)

        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        octets = decor.pdf_crud.read(document["pdf_file_id"])
        assert octets.startswith(b"%PDF")
        assert document["pdf_sha256"] == hashlib.sha256(octets).hexdigest()
        assert document["pdf_taille"] == len(octets)
        assert document["pdf_gabarit_version"] >= 1

        fichier = decor.pdf_crud.fs.get(document["pdf_file_id"])
        assert fichier.metadata["facture_id"] == identifiant
        assert fichier.metadata["numero"] == emise["numero"]
        # Lu en base : GridOut.content_type est déprécié (supprimé dans PyMongo 5)
        brut = decor.mongo_access.db["factures_pdf.files"].find_one({"_id": document["pdf_file_id"]})
        assert brut["contentType"] == "application/pdf"

    def test_les_telechargements_servent_toujours_le_meme_fichier(self, decor):
        identifiant = decor.creer_brouillon_de_test()
        decor.service.emettre(identifiant, decor.super_admin)

        premier, nom_1 = decor.service.obtenir_pdf(identifiant, decor.super_admin)
        second, nom_2 = decor.service.obtenir_pdf(identifiant, decor.super_admin)

        # Un PDF régénéré contiendrait une date de création différente : l'égalité prouve qu'on sert l'archive
        assert premier == second
        assert nom_1 == nom_2
        assert nom_1.startswith("facture-F-")

    def test_six_premiers_telechargements_simultanes_n_archivent_qu_un_pdf(self, decor):
        identifiant = decor.creer_brouillon_de_test()
        decor.service.emettre(identifiant, decor.super_admin)

        # On simule une génération ratée à l'émission : plus de PDF archivé
        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        decor.pdf_crud.delete(document["pdf_file_id"])
        decor.mongo_access.facture_collection.update_one(
            {"_id": ObjectId(identifiant)},
            {"$unset": {"pdf_file_id": "", "pdf_sha256": "", "pdf_taille": "", "pdf_gabarit_version": ""}},
        )

        with ThreadPoolExecutor(max_workers=6) as executeur:
            futurs = []
            for _ in range(6):
                futurs.append(executeur.submit(decor.service.obtenir_pdf, identifiant, decor.super_admin))
            resultats = []
            for futur in futurs:
                resultats.append(futur.result()[0])

        for octets in resultats:
            assert octets == resultats[0]

        fichiers = list(decor.pdf_crud.fs.find({"metadata.facture_id": identifiant}))
        assert len(fichiers) == 1
        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        assert document["pdf_file_id"] == fichiers[0]._id

    def test_un_fichier_altere_dans_gridfs_n_est_jamais_servi(self, decor):
        identifiant = decor.creer_brouillon_de_test()
        decor.service.emettre(identifiant, decor.super_admin)
        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        file_id = document["pdf_file_id"]

        decor.pdf_crud.delete(file_id)
        decor.pdf_crud.fs.put(
            b"%PDF-1.7 contenu modifie", _id=file_id, filename="facture.pdf",
            metadata={"facture_id": identifiant},
        )

        with pytest.raises(AppException) as erreur:
            decor.service.obtenir_pdf(identifiant, decor.super_admin)

        assert erreur.value.status_code == 500

    def test_le_pdf_d_un_brouillon_n_est_pas_archive(self, decor):
        identifiant = decor.creer_brouillon_de_test()

        octets, nom = decor.service.obtenir_pdf(identifiant, decor.super_admin)

        assert octets.startswith(b"%PDF")
        assert nom == f"brouillon-{identifiant}.pdf"
        assert list(decor.pdf_crud.fs.find({"metadata.facture_id": identifiant})) == []
        document = decor.mongo_access.facture_collection.find_one({"_id": ObjectId(identifiant)})
        assert "pdf_file_id" not in document
