"""Tests unitaires de FactureService : règles de périmètre, calculs, statuts et conflits.

Aucune base de données : le CRUD des factures et celui des organismes sont remplacés par
des versions en mémoire, et ServiceBase.__init__ est neutralisé (il ouvrirait MongoDB).
"""

import hashlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from app.core.exceptions import (
    AppException,
    AuthorizationException,
    ValidationException,
)
from app.models.facture_model import (
    INDEMNITE_RECOUVREMENT_DEFAUT_CENTS,
    FactureCreate,
    FactureDisplay,
    FactureUpdate,
    StatutFacture,
)
from app.services.base import ServiceBase
from app.services.facture_service import FactureService
from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import ConfigurationError, OperationFailure


class FauxCrudFactures:
    """CRUD en mémoire, qui reproduit le comportement du vrai (filtre sur le statut brouillon)."""

    def __init__(self):
        self.docs = {}
        self.simuler_changement_d_etat = False
        self.sessions_de_lecture = []
        self.sessions_d_emission = []
        self.pdf_deja_attache_par_un_autre = None

    def creer_brouillon(self, document):
        document["_id"] = ObjectId()
        self.docs[document["_id"]] = dict(document)
        return dict(document)

    def obtenir_facture(self, facture_oid, session=None):
        self.sessions_de_lecture.append(session)
        document = self.docs.get(facture_oid)
        if document is None:
            return None
        return dict(document)

    def lister_factures(self, query, skip=0, limit=50):
        resultat = []
        for document in self.docs.values():
            garder = True
            for cle, valeur in query.items():
                if isinstance(valeur, dict):
                    # le service n'utilise que l'opérateur $ne
                    conforme = document.get(cle) != valeur["$ne"]
                else:
                    conforme = document.get(cle) == valeur
                if not conforme:
                    garder = False
            if garder:
                resultat.append(dict(document))
        resultat.sort(key=lambda doc: doc["created_at"], reverse=True)
        return resultat[skip:skip + limit]

    def mettre_a_jour_brouillon(self, facture_oid, champs):
        if self.simuler_changement_d_etat:
            return False
        document = self.docs.get(facture_oid)
        if document is None or document.get("statut") != "brouillon":
            return False
        document.update(champs)
        return True

    def supprimer_brouillon(self, facture_oid):
        if self.simuler_changement_d_etat:
            return False
        document = self.docs.get(facture_oid)
        if document is None or document.get("statut") != "brouillon":
            return False
        del self.docs[facture_oid]
        return True

    def attacher_pdf(self, facture_oid, champs):
        document = self.docs.get(facture_oid)
        if document is None or document.get("statut") == "brouillon" or "pdf_file_id" in document:
            return False
        if self.pdf_deja_attache_par_un_autre is not None:
            document.update(self.pdf_deja_attache_par_un_autre)
            self.pdf_deja_attache_par_un_autre = None
            return False
        document.update(champs)
        return True

    def emettre_brouillon(self, facture_oid, champs, session=None):
        self.sessions_d_emission.append(session)
        if self.simuler_changement_d_etat:
            return False
        document = self.docs.get(facture_oid)
        if document is None or document.get("statut") != "brouillon":
            return False
        document.update(champs)
        return True


class FauxCrudOrganismes:
    def __init__(self):
        self.organismes = {}

    def ajouter(self, organisme_id=None, **champs) -> str:
        organisme_id = organisme_id or str(ObjectId())
        organisme = {"_id": organisme_id, "nom": f"Organisme {organisme_id[-4:]}"}
        organisme.update(champs)
        self.organismes[organisme_id] = organisme
        return organisme_id

    def obtenir_organisme(self, organisme_id):
        organisme = self.organismes.get(organisme_id)
        if organisme is None:
            return None
        return dict(organisme)


class FauxCrudPdf:
    """Stockage GridFS en mémoire."""

    def __init__(self):
        self.fichiers = {}
        self.metadonnees = {}
        self.suppressions = []

    def store(self, octets, nom_fichier, metadonnees):
        file_id = ObjectId()
        self.fichiers[file_id] = octets
        self.metadonnees[file_id] = dict(metadonnees, nom=nom_fichier)
        return file_id

    def read(self, file_id):
        return self.fichiers.get(file_id)

    def delete(self, file_id):
        self.suppressions.append(file_id)
        self.fichiers.pop(file_id, None)


class FauxCrudCompteurs:
    def __init__(self, journal=None):
        self.valeurs = {}
        self.sessions = []
        self.existants = set()
        self.journal = journal if journal is not None else []

    def assurer_existence(self, cle):
        self.journal.append(f"ensure:{cle}")
        self.existants.add(cle)

    def obtenir_valeur_suivante(self, cle, session=None):
        self.journal.append(f"next:{cle}")
        self.sessions.append(session)
        self.valeurs[cle] = self.valeurs.get(cle, 0) + 1
        return self.valeurs[cle]

    def obtenir_valeur(self, cle):
        return self.valeurs.get(cle, 0)


class FausseSession:
    def __init__(self, client):
        self.client = client

    def __enter__(self):
        return self

    def __exit__(self, type_erreur, erreur, trace):
        return False

    def with_transaction(self, callback, **options):
        self.client.options_de_transaction.append(options)
        if self.client.erreur_a_la_transaction is not None:
            raise self.client.erreur_a_la_transaction
        return callback(self)


class FauxClientMongo:
    def __init__(self, journal=None):
        self.options_de_transaction = []
        self.erreur_a_la_transaction = None
        self.derniere_session = None
        self.journal = journal if journal is not None else []

    def start_session(self):
        self.journal.append("start_session")
        self.derniere_session = FausseSession(self)
        return self.derniere_session


def utilisateur(roles, organism_id=None, email="utilisateur@test.local"):
    return SimpleNamespace(email=email, roles=roles, organism_id=organism_id)


def ligne(description="Formation", quantite_centiemes=300, prix=1999, taux=2000):
    return {
        "description": description,
        "quantite_centiemes": quantite_centiemes,
        "prix_unitaire_ht_cents": prix,
        "taux_tva_bp": taux,
    }


# Émetteur par défaut des brouillons de test : l'organisme org_a de la fixture decor
ID_ORG_A = "64b7f0c2a1b2c3d4e5f60001"


def donnees(client_id, **surcharges):
    contenu = {"client_id": client_id, "emetteur_id": ID_ORG_A, "lignes": [ligne()]}
    contenu.update(surcharges)
    return FactureCreate(**contenu)


@pytest.fixture
def decor(monkeypatch):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    generations = []

    def fausse_generation(html):
        generations.append(html)
        return b"%PDF-1.7 faux pdf n" + str(len(generations)).encode()

    monkeypatch.setattr("app.services.facture_service.generer_pdf", fausse_generation)
    pdf_crud = FauxCrudPdf()
    crud = FauxCrudFactures()
    organismes = FauxCrudOrganismes()
    journal = []
    compteur = FauxCrudCompteurs(journal)
    client_mongo = FauxClientMongo(journal)
    org_a = organismes.ajouter(ID_ORG_A)
    org_b = organismes.ajouter()
    org_c = organismes.ajouter()
    service = FactureService(
        crud=crud, organisme_crud=organismes, counter_crud=compteur, pdf_crud=pdf_crud
    )
    service.client = client_mongo
    return SimpleNamespace(
        service=service,
        crud=crud,
        organismes=organismes,
        compteur=compteur,
        client_mongo=client_mongo,
        journal=journal,
        pdf_crud=pdf_crud,
        generations=generations,
        org_a=org_a,
        org_b=org_b,
        org_c=org_c,
        admin_a=utilisateur(["Admin"], org_a, "admin.a@test.local"),
        admin_b=utilisateur(["Admin"], org_b, "admin.b@test.local"),
        admin_c=utilisateur(["Admin"], org_c, "admin.c@test.local"),
        super_admin=utilisateur(["SuperAdmin"], None, "super@test.local"),
    )


# ---------- création ----------

def test_creation_par_le_superadmin(decor):
    resultat = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    assert resultat["type"] == "facture"
    assert resultat["statut"] == "brouillon"
    assert resultat["numero"] is None
    assert resultat["emetteur_id"] == decor.org_a
    assert resultat["client_id"] == decor.org_b
    assert resultat["created_by"] == "super@test.local"
    assert resultat["date_emission"] is None
    assert isinstance(resultat["_id"], str)


def test_creation_calcule_les_totaux_en_centimes(decor):
    resultat = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    assert resultat["lignes"][0]["total_ht_cents"] == 5997
    assert resultat["total_ht_cents"] == 5997
    assert resultat["total_tva_cents"] == 1199
    assert resultat["total_ttc_cents"] == 7196
    assert resultat["detail_tva"] == [
        {"taux_bp": 2000, "base_ht_cents": 5997, "montant_tva_cents": 1199}
    ]


def test_creation_applique_les_valeurs_par_defaut(decor):
    resultat = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    assert resultat["categorie_operation"] == "prestation_services"
    assert resultat["indemnite_recouvrement_cents"] == INDEMNITE_RECOUVREMENT_DEFAUT_CENTS
    assert resultat["tva_sur_les_debits"] is False
    assert resultat["conditions_paiement"] is None
    assert resultat["taux_penalites_retard_bp"] is None


def test_creation_reprend_les_defauts_de_paiement_de_l_emetteur(decor):
    decor.organismes.organismes[decor.org_a]["conditions_paiement_defaut"] = "Paiement à 30 jours"
    decor.organismes.organismes[decor.org_a]["taux_penalites_retard_bp_defaut"] = 1500

    resultat = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    assert resultat["conditions_paiement"] == "Paiement à 30 jours"
    assert resultat["taux_penalites_retard_bp"] == 1500


def test_les_valeurs_de_la_requete_priment_sur_les_defauts_de_l_emetteur(decor):
    decor.organismes.organismes[decor.org_a]["conditions_paiement_defaut"] = "Paiement à 30 jours"

    resultat = decor.service.creer_brouillon(
        donnees(
            decor.org_b,
            conditions_paiement="Paiement comptant",
            indemnite_recouvrement_cents=0,
            categorie_operation="mixte",
            tva_sur_les_debits=True,
        ),
        decor.super_admin,
    )

    assert resultat["conditions_paiement"] == "Paiement comptant"
    assert resultat["indemnite_recouvrement_cents"] == 0
    assert resultat["categorie_operation"] == "mixte"
    assert resultat["tva_sur_les_debits"] is True


def test_les_dates_sont_stockees_en_chaine_iso(decor):
    resultat = decor.service.creer_brouillon(
        donnees(decor.org_b, date_prestation="2026-10-01", date_echeance="2026-10-31"),
        decor.super_admin,
    )

    assert resultat["date_prestation"] == "2026-10-01"
    assert resultat["date_echeance"] == "2026-10-31"


def test_le_superadmin_doit_preciser_l_emetteur(decor):
    with pytest.raises(ValidationException):
        decor.service.creer_brouillon(donnees(decor.org_b, emetteur_id=None), decor.super_admin)


def test_client_introuvable_refuse(decor):
    with pytest.raises(ValidationException):
        decor.service.creer_brouillon(donnees(str(ObjectId())), decor.super_admin)


def test_emetteur_introuvable_refuse(decor):
    with pytest.raises(ValidationException):
        decor.service.creer_brouillon(
            donnees(decor.org_b, emetteur_id=str(ObjectId())), decor.super_admin
        )


def test_client_identique_a_l_emetteur_refuse(decor):
    with pytest.raises(ValidationException):
        decor.service.creer_brouillon(donnees(decor.org_a), decor.super_admin)


def test_rien_n_est_enregistre_quand_la_creation_est_refusee(decor):
    with pytest.raises(ValidationException):
        decor.service.creer_brouillon(donnees(decor.org_a), decor.super_admin)
    assert decor.crud.docs == {}


# ---------- lecture ----------

def test_un_admin_lit_un_document_emis_adresse_a_son_organisme(decor):
    facture_id = inserer_facture_emise(decor, decor.org_b, decor.org_a)

    lu = decor.service.obtenir_facture(facture_id, decor.admin_a)

    assert lu["_id"] == facture_id


def test_un_admin_ne_lit_pas_un_brouillon_adresse_a_son_organisme(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    with pytest.raises(AppException) as erreur:
        decor.service.obtenir_facture(cree["_id"], decor.admin_b)
    assert erreur.value.status_code == 404


def test_un_admin_ne_lit_pas_un_document_adresse_a_un_autre_organisme(decor):
    facture_id = inserer_facture_emise(decor, decor.org_a, decor.org_b)

    with pytest.raises(AppException) as erreur:
        decor.service.obtenir_facture(facture_id, decor.admin_c)
    assert erreur.value.status_code == 404


def test_un_admin_ne_lit_pas_un_document_emis_par_son_organisme(decor):
    facture_id = inserer_facture_emise(decor, decor.org_a, decor.org_b)

    with pytest.raises(AppException) as erreur:
        decor.service.obtenir_facture(facture_id, decor.admin_a)
    assert erreur.value.status_code == 404


def test_un_utilisateur_sans_organisme_ne_peut_rien_lire(decor):
    facture_id = inserer_facture_emise(decor, decor.org_a, decor.org_b)

    with pytest.raises(AuthorizationException):
        decor.service.obtenir_facture(facture_id, utilisateur(["Admin"], None))


def test_le_superadmin_lit_toutes_les_factures(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    lu = decor.service.obtenir_facture(cree["_id"], decor.super_admin)
    assert lu["_id"] == cree["_id"]


def test_facture_inexistante_introuvable(decor):
    with pytest.raises(AppException) as erreur:
        decor.service.obtenir_facture(str(ObjectId()), decor.super_admin)
    assert erreur.value.status_code == 404


def test_identifiant_mal_forme_refuse(decor):
    with pytest.raises(HTTPException) as erreur:
        decor.service.obtenir_facture("pas-un-id", decor.super_admin)
    assert erreur.value.status_code == 400


# ---------- liste ----------

def preparer_trois_factures(decor):
    decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    decor.service.creer_brouillon(donnees(decor.org_c), decor.super_admin)
    decor.service.creer_brouillon(donnees(decor.org_a, emetteur_id=decor.org_b), decor.super_admin)


def test_un_admin_ne_liste_que_les_documents_emis_adresses_a_son_organisme(decor):
    recu = inserer_facture_emise(decor, decor.org_b, decor.org_a)
    inserer_facture_emise(decor, decor.org_a, decor.org_c)
    decor.service.creer_brouillon(
        donnees(decor.org_a, emetteur_id=decor.org_b), decor.super_admin
    )

    resultat = decor.service.lister_factures(decor.admin_a)

    assert len(resultat) == 1
    assert resultat[0]["_id"] == recu
    assert decor.service.lister_factures(decor.admin_a, statut=StatutFacture.BROUILLON) == []


def test_le_superadmin_liste_tout_et_peut_filtrer_par_emetteur(decor):
    preparer_trois_factures(decor)

    assert len(decor.service.lister_factures(decor.super_admin)) == 3
    filtre = decor.service.lister_factures(decor.super_admin, emetteur_id=decor.org_b)
    assert len(filtre) == 1
    assert filtre[0]["emetteur_id"] == decor.org_b


def test_le_filtre_emetteur_est_ignore_pour_un_admin(decor):
    recu = inserer_facture_emise(decor, decor.org_b, decor.org_a)

    resultat = decor.service.lister_factures(decor.admin_a, emetteur_id=decor.org_c)

    assert len(resultat) == 1
    assert resultat[0]["_id"] == recu


def test_filtre_par_statut(decor):
    preparer_trois_factures(decor)

    assert len(decor.service.lister_factures(decor.super_admin, statut=StatutFacture.BROUILLON)) == 3
    assert decor.service.lister_factures(decor.super_admin, statut=StatutFacture.EMISE) == []


def test_pagination_et_tri_du_plus_recent_au_plus_ancien(decor):
    preparer_trois_factures(decor)
    maintenant = datetime.now(timezone.utc)
    for decalage, document in enumerate(decor.crud.docs.values()):
        document["created_at"] = maintenant + timedelta(minutes=decalage)

    toutes = decor.service.lister_factures(decor.super_admin)
    dates = []
    for facture in toutes:
        dates.append(facture["created_at"])
    assert dates == sorted(dates, reverse=True)

    page = decor.service.lister_factures(decor.super_admin, skip=1, limit=1)
    assert len(page) == 1
    assert page[0]["_id"] == toutes[1]["_id"]


# ---------- modification ----------

def test_modification_des_lignes_recalcule_les_totaux(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    modif = FactureUpdate(lignes=[
        ligne("Formation", quantite_centiemes=200, prix=1000, taux=2000),
        ligne("Support", quantite_centiemes=100, prix=500, taux=550),
    ])
    resultat = decor.service.mettre_a_jour_brouillon(cree["_id"], modif, decor.super_admin)

    assert len(resultat["lignes"]) == 2
    assert resultat["total_ht_cents"] == 2500
    # 2000 x 20 % = 400 ; 500 x 5,5 % = 27,5 arrondi à 28
    assert resultat["total_tva_cents"] == 428
    assert resultat["total_ttc_cents"] == 2928


def test_modification_d_un_seul_champ_ne_touche_pas_au_reste(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    resultat = decor.service.mettre_a_jour_brouillon(
        cree["_id"], FactureUpdate(date_echeance="2026-11-15"), decor.super_admin
    )

    assert resultat["date_echeance"] == "2026-11-15"
    assert resultat["total_ttc_cents"] == 7196
    assert resultat["client_id"] == decor.org_b
    assert resultat["statut"] == "brouillon"
    assert resultat["numero"] is None


def test_une_date_peut_etre_effacee(decor):
    cree = decor.service.creer_brouillon(
        donnees(decor.org_b, date_echeance="2026-10-31"), decor.super_admin
    )
    resultat = decor.service.mettre_a_jour_brouillon(
        cree["_id"], FactureUpdate(date_echeance=None), decor.super_admin
    )
    assert resultat["date_echeance"] is None


def test_modification_de_la_categorie(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    resultat = decor.service.mettre_a_jour_brouillon(
        cree["_id"], FactureUpdate(categorie_operation="mixte"), decor.super_admin
    )
    assert resultat["categorie_operation"] == "mixte"


def test_changement_de_client(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    resultat = decor.service.mettre_a_jour_brouillon(
        cree["_id"], FactureUpdate(client_id=decor.org_c), decor.super_admin
    )
    assert resultat["client_id"] == decor.org_c


def test_changement_de_client_vers_l_emetteur_refuse(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    with pytest.raises(ValidationException):
        decor.service.mettre_a_jour_brouillon(
            cree["_id"], FactureUpdate(client_id=decor.org_a), decor.super_admin
        )


def test_changement_de_client_vers_un_inconnu_refuse(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    with pytest.raises(ValidationException):
        decor.service.mettre_a_jour_brouillon(
            cree["_id"], FactureUpdate(client_id=str(ObjectId())), decor.super_admin
        )


def test_client_et_lignes_ne_peuvent_pas_etre_vides(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    with pytest.raises(ValidationException):
        decor.service.mettre_a_jour_brouillon(cree["_id"], FactureUpdate(client_id=None), decor.super_admin)
    with pytest.raises(ValidationException):
        decor.service.mettre_a_jour_brouillon(cree["_id"], FactureUpdate(lignes=None), decor.super_admin)


def test_un_admin_ne_modifie_pas_un_brouillon_adresse_a_son_organisme(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    with pytest.raises(AppException) as erreur:
        decor.service.mettre_a_jour_brouillon(
            cree["_id"], FactureUpdate(date_echeance="2026-11-15"), decor.admin_b
        )
    assert erreur.value.status_code == 404


def inserer_facture_emise(decor, emetteur_id, client_id=None):
    oid = ObjectId()
    decor.crud.docs[oid] = {
        "_id": oid,
        "statut": "emise",
        "numero": "F-2026-001",
        "emetteur_id": emetteur_id,
        "client_id": client_id,
        "created_at": datetime.now(timezone.utc),
    }
    return str(oid)


def test_une_facture_emise_ne_peut_etre_ni_modifiee_ni_supprimee(decor):
    facture_id = inserer_facture_emise(decor, decor.org_a)

    with pytest.raises(AppException) as erreur:
        decor.service.mettre_a_jour_brouillon(facture_id, FactureUpdate(date_echeance="2026-11-15"), decor.super_admin)
    assert erreur.value.status_code == 409

    with pytest.raises(AppException) as erreur:
        decor.service.supprimer_brouillon(facture_id, decor.super_admin)
    assert erreur.value.status_code == 409

    assert ObjectId(facture_id) in decor.crud.docs


def test_conflit_si_le_statut_change_pendant_la_modification(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    decor.crud.simuler_changement_d_etat = True

    with pytest.raises(AppException) as erreur:
        decor.service.mettre_a_jour_brouillon(
            cree["_id"], FactureUpdate(date_echeance="2026-11-15"), decor.super_admin
        )
    assert erreur.value.status_code == 409


# ---------- suppression ----------

def test_suppression_d_un_brouillon(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)

    assert decor.service.supprimer_brouillon(cree["_id"], decor.super_admin) is None

    with pytest.raises(AppException) as erreur:
        decor.service.obtenir_facture(cree["_id"], decor.super_admin)
    assert erreur.value.status_code == 404


def test_un_admin_ne_supprime_pas_un_brouillon_adresse_a_son_organisme(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    with pytest.raises(AppException) as erreur:
        decor.service.supprimer_brouillon(cree["_id"], decor.admin_b)
    assert erreur.value.status_code == 404
    assert len(decor.crud.docs) == 1


def test_conflit_si_le_statut_change_pendant_la_suppression(decor):
    cree = decor.service.creer_brouillon(donnees(decor.org_b), decor.super_admin)
    decor.crud.simuler_changement_d_etat = True

    with pytest.raises(AppException) as erreur:
        decor.service.supprimer_brouillon(cree["_id"], decor.super_admin)
    assert erreur.value.status_code == 409


# ---------- émission ----------

PARIS = ZoneInfo("Europe/Paris")


def fixer_la_date(monkeypatch, annee=2026, mois=10, jour=1, heure=10, minute=0):
    maintenant = datetime(annee, mois, jour, heure, minute, tzinfo=PARIS)
    monkeypatch.setattr("app.services.facture_service.heure_actuelle_paris", lambda: maintenant)


def completer_les_organismes(decor):
    decor.organismes.organismes[decor.org_a].update({
        "nom": "Ecole Emettrice",
        "adresse": "1 rue des Ecoles",
        "code_postal": "35000",
        "ville": "Rennes",
        "contact": "contact@ecole.test",
        "org_code": "ECOLE",
        "siren": "443061841",
        "siret": "44306184100047",
        "forme_juridique": "SAS",
        "tva_intracom": "FR00443061841",
        "iban": "FR7630006000011234567890189",
        "bic": "AGRIFRPP",
        "numero_declaration_activite": "11750000000",
        "admin_ids": ["ne-doit-pas-etre-copie"],
    })
    decor.organismes.organismes[decor.org_b].update({
        "nom": "Centre Client",
        "adresse": "2 avenue du Centre",
        "code_postal": "44000",
        "ville": "Nantes",
        "contact": "contact@centre.test",
        "siren": "552032534",
        "iban": "FR7630006000011234567890189",
        "bic": "AGRIFRPP",
    })


def creer_brouillon_pret(decor, **surcharges):
    contenu = {
        "date_prestation": "2026-09-15",
        "date_echeance": "2026-10-31",
        "conditions_paiement": "Paiement à 30 jours",
        "taux_penalites_retard_bp": 1500,
    }
    contenu.update(surcharges)
    return decor.service.creer_brouillon(donnees(decor.org_b, **contenu), decor.super_admin)


@pytest.fixture
def emission(decor, monkeypatch):
    fixer_la_date(monkeypatch)
    completer_les_organismes(decor)
    return decor


def test_emission_nominale(emission):
    brouillon = creer_brouillon_pret(emission)

    resultat = emission.service.emettre(brouillon["_id"], emission.super_admin)

    assert resultat["statut"] == "emise"
    assert resultat["numero"] == "F-2026-001"
    assert resultat["date_emission"] == "2026-10-01"
    assert resultat["emise_par"] == "super@test.local"
    assert resultat["emise_at"] is not None
    assert resultat["total_ttc_cents"] == 7196


def test_le_resultat_est_valide_par_le_modele_d_affichage(emission):
    brouillon = creer_brouillon_pret(emission)
    resultat = emission.service.emettre(brouillon["_id"], emission.super_admin)

    affichage = FactureDisplay(**resultat)

    assert affichage.numero == "F-2026-001"
    assert affichage.emetteur.siren == "443061841"
    assert affichage.client.siren == "552032534"


def test_les_snapshots_sont_figes_dans_la_facture(emission):
    brouillon = creer_brouillon_pret(emission)
    resultat = emission.service.emettre(brouillon["_id"], emission.super_admin)

    emetteur = resultat["emetteur"]
    client = resultat["client"]

    assert emetteur["organism_id"] == emission.org_a
    assert emetteur["iban"] == "FR7630006000011234567890189"
    assert emetteur["numero_declaration_activite"] == "11750000000"
    assert "admin_ids" not in emetteur
    assert client["organism_id"] == emission.org_b
    assert client["nom"] == "Centre Client"
    assert "iban" not in client
    assert "bic" not in client

    # Les références vivantes restent présentes à côté des snapshots
    assert resultat["emetteur_id"] == emission.org_a
    assert resultat["client_id"] == emission.org_b


def test_modifier_l_organisme_apres_l_emission_ne_change_pas_la_facture(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.service.emettre(brouillon["_id"], emission.super_admin)

    emission.organismes.organismes[emission.org_a]["ville"] = "Nouvelle ville"
    relue = emission.service.obtenir_facture(brouillon["_id"], emission.super_admin)

    assert relue["emetteur"]["ville"] == "Rennes"


def test_les_numeros_se_suivent(emission):
    premiere = emission.service.emettre(creer_brouillon_pret(emission)["_id"], emission.super_admin)
    seconde = emission.service.emettre(creer_brouillon_pret(emission)["_id"], emission.super_admin)

    assert premiere["numero"] == "F-2026-001"
    assert seconde["numero"] == "F-2026-002"


def test_l_annee_du_numero_est_celle_de_la_date_d_emission_a_paris(decor, monkeypatch):
    completer_les_organismes(decor)

    fixer_la_date(monkeypatch, 2026, 12, 31, 23, 30)
    premiere = decor.service.emettre(
        creer_brouillon_pret(decor, date_echeance="2027-01-31")["_id"], decor.super_admin
    )

    # 00h30 à Paris le 1er janvier : nouvelle année, nouvelle séquence
    fixer_la_date(monkeypatch, 2027, 1, 1, 0, 30)
    seconde = decor.service.emettre(
        creer_brouillon_pret(decor, date_echeance="2027-01-31")["_id"], decor.super_admin
    )

    assert premiere["numero"] == "F-2026-001"
    assert seconde["numero"] == "F-2027-001"
    assert seconde["date_emission"] == "2027-01-01"


def test_l_emission_utilise_la_transaction_pour_tout(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.service.emettre(brouillon["_id"], emission.super_admin)

    session = emission.client_mongo.derniere_session
    assert session is not None
    assert emission.compteur.sessions == [session]
    assert emission.crud.sessions_d_emission == [session]
    assert session in emission.crud.sessions_de_lecture

    options = emission.client_mongo.options_de_transaction[0]
    assert options["write_concern"].document == {"w": "majority"}


def test_champs_manquants_listes_en_une_seule_erreur_sans_rien_consommer(emission):
    emission.organismes.organismes[emission.org_a]["siren"] = ""
    emission.organismes.organismes[emission.org_b]["ville"] = ""
    brouillon = creer_brouillon_pret(emission)
    incomplet = emission.service.mettre_a_jour_brouillon(
        brouillon["_id"],
        FactureUpdate(date_echeance=None, conditions_paiement=None),
        emission.super_admin,
    )

    with pytest.raises(ValidationException) as erreur:
        emission.service.emettre(incomplet["_id"], emission.super_admin)

    message = erreur.value.message
    assert "Organisme émetteur : SIREN manquant" in message
    assert "Client : ville manquant" in message
    assert "date d'échéance manquante" in message
    assert "conditions de paiement manquantes" in message
    assert "SuperAdmin" in message

    assert emission.compteur.valeurs == {}
    assert emission.crud.docs[ObjectId(incomplet["_id"])]["statut"] == "brouillon"
    assert emission.crud.docs[ObjectId(incomplet["_id"])]["numero"] is None


def test_le_message_ne_renvoie_au_superadmin_que_pour_un_probleme_d_organisme(emission):
    brouillon = creer_brouillon_pret(emission)
    incomplet = emission.service.mettre_a_jour_brouillon(
        brouillon["_id"], FactureUpdate(conditions_paiement=None), emission.super_admin
    )

    with pytest.raises(ValidationException) as erreur:
        emission.service.emettre(incomplet["_id"], emission.super_admin)

    assert "conditions de paiement manquantes" in erreur.value.message
    assert "SuperAdmin" not in erreur.value.message


def test_une_facture_deja_emise_ne_peut_pas_l_etre_une_seconde_fois(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.service.emettre(brouillon["_id"], emission.super_admin)

    with pytest.raises(AppException) as erreur:
        emission.service.emettre(brouillon["_id"], emission.super_admin)

    assert erreur.value.status_code == 409
    assert emission.compteur.valeurs == {"facture-2026": 1}


def test_une_facture_emise_n_est_plus_modifiable_ni_supprimable(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.service.emettre(brouillon["_id"], emission.super_admin)

    with pytest.raises(AppException) as erreur:
        emission.service.mettre_a_jour_brouillon(
            brouillon["_id"], FactureUpdate(date_echeance="2026-12-31"), emission.super_admin
        )
    assert erreur.value.status_code == 409

    with pytest.raises(AppException) as erreur:
        emission.service.supprimer_brouillon(brouillon["_id"], emission.super_admin)
    assert erreur.value.status_code == 409


def test_un_admin_n_emet_pas_un_brouillon_adresse_a_son_organisme(emission):
    brouillon = creer_brouillon_pret(emission)

    with pytest.raises(AppException) as erreur:
        emission.service.emettre(brouillon["_id"], emission.admin_b)

    assert erreur.value.status_code == 404
    assert emission.compteur.valeurs == {}


def test_facture_inexistante_ou_identifiant_mal_forme(emission):
    with pytest.raises(AppException) as erreur:
        emission.service.emettre(str(ObjectId()), emission.super_admin)
    assert erreur.value.status_code == 404

    with pytest.raises(HTTPException) as erreur_id:
        emission.service.emettre("pas-un-id", emission.super_admin)
    assert erreur_id.value.status_code == 400


def test_conflit_si_le_brouillon_change_d_etat_pendant_l_emission(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.crud.simuler_changement_d_etat = True

    with pytest.raises(AppException) as erreur:
        emission.service.emettre(brouillon["_id"], emission.super_admin)

    assert erreur.value.status_code == 409


def test_sans_transactions_l_emission_echoue_au_lieu_de_continuer(emission):
    brouillon = creer_brouillon_pret(emission)

    emission.client_mongo.erreur_a_la_transaction = OperationFailure(
        "Transaction numbers are only allowed on a replica set member or mongos", code=20
    )
    with pytest.raises(AppException) as erreur:
        emission.service.emettre(brouillon["_id"], emission.super_admin)
    assert erreur.value.status_code == 503

    emission.client_mongo.erreur_a_la_transaction = ConfigurationError("sessions non supportées")
    with pytest.raises(AppException) as erreur_config:
        emission.service.emettre(brouillon["_id"], emission.super_admin)
    assert erreur_config.value.status_code == 503

    assert emission.crud.docs[ObjectId(brouillon["_id"])]["statut"] == "brouillon"


def test_une_autre_erreur_mongodb_n_est_pas_masquee(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.client_mongo.erreur_a_la_transaction = OperationFailure("autre problème", code=1)

    with pytest.raises(OperationFailure):
        emission.service.emettre(brouillon["_id"], emission.super_admin)


def test_les_compteurs_sont_crees_avant_le_debut_de_la_transaction(emission):
    """Non-régression : un compteur créé pendant la transaction serait invisible dans son
    instantané, et la première émission de l'année échouerait ('Compteur introuvable')."""
    brouillon = creer_brouillon_pret(emission)
    emission.journal.clear()

    emission.service.emettre(brouillon["_id"], emission.super_admin)

    assert emission.journal.index("ensure:facture-2026") < emission.journal.index("start_session")
    assert emission.journal.index("ensure:facture-2027") < emission.journal.index("start_session")
    assert emission.journal.index("start_session") < emission.journal.index("next:facture-2026")


def test_le_compteur_de_l_annee_suivante_est_aussi_prepare_pour_le_passage_de_minuit(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.service.emettre(brouillon["_id"], emission.super_admin)

    assert emission.compteur.existants == {"facture-2026", "facture-2027"}


# ---------- PDF : archivage et téléchargement ----------

def emettre_une_facture(emission):
    brouillon = creer_brouillon_pret(emission)
    return emission.service.emettre(brouillon["_id"], emission.super_admin)


def document_en_base(decor, facture_id):
    return decor.crud.docs[ObjectId(facture_id)]


def test_l_emission_archive_le_pdf(emission):
    emise = emettre_une_facture(emission)

    document = document_en_base(emission, emise["_id"])
    assert len(emission.generations) == 1
    assert len(emission.pdf_crud.fichiers) == 1

    octets = emission.pdf_crud.fichiers[document["pdf_file_id"]]
    assert octets.startswith(b"%PDF")
    assert document["pdf_sha256"] == hashlib.sha256(octets).hexdigest()
    assert document["pdf_taille"] == len(octets)
    assert document["pdf_gabarit_version"] == 1
    assert document["pdf_genere_at"] is not None

    metadonnees = emission.pdf_crud.metadonnees[document["pdf_file_id"]]
    assert metadonnees["facture_id"] == emise["_id"]
    assert metadonnees["numero"] == "F-2026-001"
    assert metadonnees["sha256"] == document["pdf_sha256"]
    assert metadonnees["nom"] == "facture-F-2026-001.pdf"


def test_le_pdf_est_genere_a_partir_des_snapshots_figes(emission):
    emettre_une_facture(emission)

    html = emission.generations[0]
    assert "F-2026-001" in html
    assert "Ecole Emettrice" in html
    assert "IBAN FR7630006000011234567890189" in html
    assert 'class="filigrane"' not in html


def test_une_erreur_de_generation_ne_remet_pas_en_cause_l_emission(emission, monkeypatch):
    def en_panne(html):
        raise RuntimeError("WeasyPrint en panne")

    monkeypatch.setattr("app.services.facture_service.generer_pdf", en_panne)

    emise = emettre_une_facture(emission)

    assert emise["statut"] == "emise"
    assert emise["numero"] == "F-2026-001"
    assert "pdf_file_id" not in document_en_base(emission, emise["_id"])
    assert emission.pdf_crud.fichiers == {}


def test_l_emission_fonctionne_meme_sans_weasyprint(emission, monkeypatch):
    monkeypatch.setattr("app.services.facture_service.generer_pdf", None)

    emise = emettre_une_facture(emission)

    assert emise["statut"] == "emise"
    assert emission.pdf_crud.fichiers == {}


def test_telechargement_d_une_facture_emise_sert_l_archive_sans_regenerer(emission):
    emise = emettre_une_facture(emission)

    octets_1, nom_1 = emission.service.obtenir_pdf(emise["_id"], emission.super_admin)
    octets_2, nom_2 = emission.service.obtenir_pdf(emise["_id"], emission.super_admin)

    assert octets_1 == octets_2
    assert nom_1 == nom_2 == "facture-F-2026-001.pdf"
    assert len(emission.generations) == 1


def test_le_pdf_manquant_est_genere_au_premier_telechargement_puis_archive(emission, monkeypatch):
    def en_panne(html):
        raise RuntimeError("panne à l'émission")

    monkeypatch.setattr("app.services.facture_service.generer_pdf", en_panne)
    emise = emettre_une_facture(emission)
    assert "pdf_file_id" not in document_en_base(emission, emise["_id"])

    appels = []

    def retablie(html):
        appels.append(html)
        return b"%PDF-1.7 genere au telechargement"

    monkeypatch.setattr("app.services.facture_service.generer_pdf", retablie)

    octets_1, _ = emission.service.obtenir_pdf(emise["_id"], emission.super_admin)
    octets_2, _ = emission.service.obtenir_pdf(emise["_id"], emission.super_admin)

    assert octets_1 == octets_2 == b"%PDF-1.7 genere au telechargement"
    assert len(appels) == 1
    assert "pdf_file_id" in document_en_base(emission, emise["_id"])


def test_un_pdf_altere_n_est_jamais_servi(emission):
    emise = emettre_une_facture(emission)
    file_id = document_en_base(emission, emise["_id"])["pdf_file_id"]
    emission.pdf_crud.fichiers[file_id] = b"%PDF-1.7 contenu modifie"

    with pytest.raises(AppException) as erreur:
        emission.service.obtenir_pdf(emise["_id"], emission.super_admin)

    assert erreur.value.status_code == 500
    assert "altéré" in erreur.value.message


def test_un_pdf_archive_introuvable_est_signale(emission):
    emise = emettre_une_facture(emission)
    file_id = document_en_base(emission, emise["_id"])["pdf_file_id"]
    del emission.pdf_crud.fichiers[file_id]

    with pytest.raises(AppException) as erreur:
        emission.service.obtenir_pdf(emise["_id"], emission.super_admin)

    assert erreur.value.status_code == 500
    assert "introuvable" in erreur.value.message


def test_deux_generations_concurrentes_ne_gardent_qu_un_pdf(emission, monkeypatch):
    """Un autre appel archive son PDF entre notre génération et notre rattachement : le nôtre est
    supprimé et on sert celui de l'archive."""
    def en_panne(html):
        raise RuntimeError("panne à l'émission")

    monkeypatch.setattr("app.services.facture_service.generer_pdf", en_panne)
    emise = emettre_une_facture(emission)
    monkeypatch.setattr(
        "app.services.facture_service.generer_pdf", lambda html: b"%PDF-1.7 version perdante"
    )

    octets_gagnants = b"%PDF-1.7 version gagnante"
    id_gagnant = ObjectId()
    emission.pdf_crud.fichiers[id_gagnant] = octets_gagnants
    emission.crud.pdf_deja_attache_par_un_autre = {
        "pdf_file_id": id_gagnant,
        "pdf_sha256": hashlib.sha256(octets_gagnants).hexdigest(),
    }

    octets, _ = emission.service.obtenir_pdf(emise["_id"], emission.super_admin)

    assert octets == octets_gagnants
    assert len(emission.pdf_crud.suppressions) == 1
    assert len(emission.pdf_crud.fichiers) == 1


def test_un_brouillon_donne_un_pdf_filigrane_jamais_archive(emission):
    brouillon = creer_brouillon_pret(emission)

    octets, nom = emission.service.obtenir_pdf(brouillon["_id"], emission.super_admin)

    assert octets.startswith(b"%PDF")
    assert nom == f"brouillon-{brouillon['_id']}.pdf"
    html = emission.generations[0]
    assert 'class="filigrane">BROUILLON<' in html
    assert "F-2026" not in html
    assert emission.pdf_crud.fichiers == {}
    assert "pdf_file_id" not in document_en_base(emission, brouillon["_id"])


def test_le_pdf_d_un_brouillon_utilise_les_organismes_actuels(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.organismes.organismes[emission.org_a]["nom"] = "Nom modifié depuis"

    emission.service.obtenir_pdf(brouillon["_id"], emission.super_admin)

    assert "Nom modifié depuis" in emission.generations[0]


def test_le_pdf_est_regenere_a_chaque_demande_pour_un_brouillon(emission):
    brouillon = creer_brouillon_pret(emission)
    emission.service.obtenir_pdf(brouillon["_id"], emission.super_admin)
    emission.service.obtenir_pdf(brouillon["_id"], emission.super_admin)
    assert len(emission.generations) == 2


def test_un_admin_telecharge_le_pdf_d_un_document_emis_adresse_a_son_organisme(emission):
    emise = emettre_une_facture(emission)

    octets, nom = emission.service.obtenir_pdf(emise["_id"], emission.admin_b)

    assert octets.startswith(b"%PDF")
    assert nom == "facture-F-2026-001.pdf"


def test_pdf_hors_perimetre_est_introuvable(emission):
    emise = emettre_une_facture(emission)

    with pytest.raises(AppException) as erreur:
        emission.service.obtenir_pdf(emise["_id"], emission.admin_c)

    assert erreur.value.status_code == 404


def test_un_admin_n_obtient_pas_le_pdf_d_un_brouillon(emission):
    brouillon = creer_brouillon_pret(emission)

    with pytest.raises(AppException) as erreur:
        emission.service.obtenir_pdf(brouillon["_id"], emission.admin_b)

    assert erreur.value.status_code == 404


def test_telechargement_sans_weasyprint_renvoie_503(emission, monkeypatch):
    brouillon = creer_brouillon_pret(emission)
    monkeypatch.setattr("app.services.facture_service.generer_pdf", None)

    with pytest.raises(AppException) as erreur:
        emission.service.obtenir_pdf(brouillon["_id"], emission.super_admin)

    assert erreur.value.status_code == 503


def test_facture_inexistante_ou_identifiant_mal_forme_pour_le_pdf(emission):
    with pytest.raises(AppException) as erreur:
        emission.service.obtenir_pdf(str(ObjectId()), emission.super_admin)
    assert erreur.value.status_code == 404

    with pytest.raises(HTTPException) as erreur_id:
        emission.service.obtenir_pdf("pas-un-id", emission.super_admin)
    assert erreur_id.value.status_code == 400


def test_nom_de_fichier_sans_caracteres_dangereux(decor):
    nom = decor.service._nom_de_fichier("facture", '../../etc/passwd" ; rm -rf')
    assert "/" not in nom
    assert '"' not in nom
    assert " " not in nom
    assert nom.endswith(".pdf")
    assert nom == "facture-______etc_passwd____rm_-rf.pdf"
