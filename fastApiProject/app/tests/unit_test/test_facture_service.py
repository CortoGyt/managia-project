"""Tests unitaires de FactureService : règles de périmètre, calculs, statuts et conflits.

Aucune base de données : le CRUD des factures et celui des organismes sont remplacés par
des versions en mémoire, et ServiceBase.__init__ est neutralisé (il ouvrirait MongoDB).
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from app.core.exceptions import (
    AppException,
    AuthorizationException,
    ValidationException,
)
from app.models.facture_model import (
    INDEMNITE_RECOUVREMENT_DEFAUT_CENTS,
    FactureCreate,
    FactureUpdate,
    StatutFacture,
)
from app.services.base import ServiceBase
from app.services.facture_service import FactureService
from bson import ObjectId
from fastapi import HTTPException


class FakeFactureCRUD:
    """CRUD en mémoire, qui reproduit le comportement du vrai (filtre sur le statut brouillon)."""

    def __init__(self):
        self.docs = {}
        self.simuler_changement_d_etat = False

    def create_brouillon(self, document):
        document["_id"] = ObjectId()
        self.docs[document["_id"]] = dict(document)
        return dict(document)

    def get_facture(self, facture_oid):
        document = self.docs.get(facture_oid)
        if document is None:
            return None
        return dict(document)

    def list_factures(self, query, skip=0, limit=50):
        resultat = []
        for document in self.docs.values():
            garder = True
            for cle, valeur in query.items():
                if document.get(cle) != valeur:
                    garder = False
            if garder:
                resultat.append(dict(document))
        resultat.sort(key=lambda doc: doc["created_at"], reverse=True)
        return resultat[skip:skip + limit]

    def update_brouillon(self, facture_oid, champs):
        if self.simuler_changement_d_etat:
            return False
        document = self.docs.get(facture_oid)
        if document is None or document.get("statut") != "brouillon":
            return False
        document.update(champs)
        return True

    def delete_brouillon(self, facture_oid):
        if self.simuler_changement_d_etat:
            return False
        document = self.docs.get(facture_oid)
        if document is None or document.get("statut") != "brouillon":
            return False
        del self.docs[facture_oid]
        return True


class FakeOrganismeCRUD:
    def __init__(self):
        self.organismes = {}

    def ajouter(self, **champs) -> str:
        organisme_id = str(ObjectId())
        organisme = {"_id": organisme_id, "nom": f"Organisme {organisme_id[-4:]}"}
        organisme.update(champs)
        self.organismes[organisme_id] = organisme
        return organisme_id

    def get_organisme(self, organisme_id):
        organisme = self.organismes.get(organisme_id)
        if organisme is None:
            return None
        return dict(organisme)


def utilisateur(roles, organism_id=None, email="utilisateur@test.local"):
    return SimpleNamespace(email=email, roles=roles, organism_id=organism_id)


def ligne(description="Formation", quantite_centiemes=300, prix=1999, taux=2000):
    return {
        "description": description,
        "quantite_centiemes": quantite_centiemes,
        "prix_unitaire_ht_cents": prix,
        "taux_tva_bp": taux,
    }


def donnees(client_id, **surcharges):
    contenu = {"client_id": client_id, "lignes": [ligne()]}
    contenu.update(surcharges)
    return FactureCreate(**contenu)


@pytest.fixture
def decor(monkeypatch):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    crud = FakeFactureCRUD()
    organismes = FakeOrganismeCRUD()
    org_a = organismes.ajouter()
    org_b = organismes.ajouter()
    org_c = organismes.ajouter()
    return SimpleNamespace(
        service=FactureService(crud=crud, organisme_crud=organismes),
        crud=crud,
        organismes=organismes,
        org_a=org_a,
        org_b=org_b,
        org_c=org_c,
        admin_a=utilisateur(["Admin"], org_a, "admin.a@test.local"),
        admin_b=utilisateur(["Admin"], org_b, "admin.b@test.local"),
        super_admin=utilisateur(["SuperAdmin"], None, "super@test.local"),
    )


# ---------- création ----------

def test_creation_par_un_admin(decor):
    resultat = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    assert resultat["type"] == "facture"
    assert resultat["statut"] == "brouillon"
    assert resultat["numero"] is None
    assert resultat["emetteur_id"] == decor.org_a
    assert resultat["client_id"] == decor.org_b
    assert resultat["created_by"] == "admin.a@test.local"
    assert resultat["date_emission"] is None
    assert isinstance(resultat["_id"], str)


def test_creation_calcule_les_totaux_en_centimes(decor):
    resultat = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    assert resultat["lignes"][0]["total_ht_cents"] == 5997
    assert resultat["total_ht_cents"] == 5997
    assert resultat["total_tva_cents"] == 1199
    assert resultat["total_ttc_cents"] == 7196
    assert resultat["detail_tva"] == [
        {"taux_bp": 2000, "base_ht_cents": 5997, "montant_tva_cents": 1199}
    ]


def test_creation_applique_les_valeurs_par_defaut(decor):
    resultat = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    assert resultat["categorie_operation"] == "prestation_services"
    assert resultat["indemnite_recouvrement_cents"] == INDEMNITE_RECOUVREMENT_DEFAUT_CENTS
    assert resultat["tva_sur_les_debits"] is False
    assert resultat["conditions_paiement"] is None
    assert resultat["taux_penalites_retard_bp"] is None


def test_creation_reprend_les_defauts_de_paiement_de_l_emetteur(decor):
    decor.organismes.organismes[decor.org_a]["conditions_paiement_defaut"] = "Paiement à 30 jours"
    decor.organismes.organismes[decor.org_a]["taux_penalites_retard_bp_defaut"] = 1500

    resultat = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    assert resultat["conditions_paiement"] == "Paiement à 30 jours"
    assert resultat["taux_penalites_retard_bp"] == 1500


def test_les_valeurs_de_la_requete_priment_sur_les_defauts_de_l_emetteur(decor):
    decor.organismes.organismes[decor.org_a]["conditions_paiement_defaut"] = "Paiement à 30 jours"

    resultat = decor.service.create_brouillon(
        donnees(
            decor.org_b,
            conditions_paiement="Paiement comptant",
            indemnite_recouvrement_cents=0,
            categorie_operation="mixte",
            tva_sur_les_debits=True,
        ),
        decor.admin_a,
    )

    assert resultat["conditions_paiement"] == "Paiement comptant"
    assert resultat["indemnite_recouvrement_cents"] == 0
    assert resultat["categorie_operation"] == "mixte"
    assert resultat["tva_sur_les_debits"] is True


def test_les_dates_sont_stockees_en_chaine_iso(decor):
    resultat = decor.service.create_brouillon(
        donnees(decor.org_b, date_prestation="2026-10-01", date_echeance="2026-10-31"),
        decor.admin_a,
    )

    assert resultat["date_prestation"] == "2026-10-01"
    assert resultat["date_echeance"] == "2026-10-31"


def test_le_superadmin_doit_preciser_l_emetteur(decor):
    with pytest.raises(ValidationException):
        decor.service.create_brouillon(donnees(decor.org_b), decor.super_admin)


def test_le_superadmin_cree_au_nom_d_un_organisme(decor):
    resultat = decor.service.create_brouillon(
        donnees(decor.org_b, emetteur_id=decor.org_a), decor.super_admin
    )

    assert resultat["emetteur_id"] == decor.org_a
    assert resultat["created_by"] == "super@test.local"


def test_un_admin_ne_peut_pas_facturer_au_nom_d_un_autre_organisme(decor):
    with pytest.raises(AuthorizationException):
        decor.service.create_brouillon(
            donnees(decor.org_c, emetteur_id=decor.org_b), decor.admin_a
        )


def test_un_admin_peut_preciser_son_propre_organisme(decor):
    resultat = decor.service.create_brouillon(
        donnees(decor.org_b, emetteur_id=decor.org_a), decor.admin_a
    )
    assert resultat["emetteur_id"] == decor.org_a


def test_un_utilisateur_sans_organisme_est_refuse(decor):
    sans_organisme = utilisateur(["Admin"], None)
    with pytest.raises(AuthorizationException):
        decor.service.create_brouillon(donnees(decor.org_b), sans_organisme)


def test_client_introuvable_refuse(decor):
    with pytest.raises(ValidationException):
        decor.service.create_brouillon(donnees(str(ObjectId())), decor.admin_a)


def test_emetteur_introuvable_refuse(decor):
    with pytest.raises(ValidationException):
        decor.service.create_brouillon(
            donnees(decor.org_b, emetteur_id=str(ObjectId())), decor.super_admin
        )


def test_client_identique_a_l_emetteur_refuse(decor):
    with pytest.raises(ValidationException):
        decor.service.create_brouillon(donnees(decor.org_a), decor.admin_a)


def test_rien_n_est_enregistre_quand_la_creation_est_refusee(decor):
    with pytest.raises(ValidationException):
        decor.service.create_brouillon(donnees(decor.org_a), decor.admin_a)
    assert decor.crud.docs == {}


# ---------- lecture ----------

def test_lecture_dans_son_perimetre(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    lu = decor.service.get_facture(cree["_id"], decor.admin_a)
    assert lu["_id"] == cree["_id"]


def test_une_facture_d_un_autre_organisme_est_introuvable(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    with pytest.raises(AppException) as erreur:
        decor.service.get_facture(cree["_id"], decor.admin_b)
    assert erreur.value.status_code == 404


def test_le_superadmin_lit_toutes_les_factures(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    lu = decor.service.get_facture(cree["_id"], decor.super_admin)
    assert lu["_id"] == cree["_id"]


def test_facture_inexistante_introuvable(decor):
    with pytest.raises(AppException) as erreur:
        decor.service.get_facture(str(ObjectId()), decor.admin_a)
    assert erreur.value.status_code == 404


def test_identifiant_mal_forme_refuse(decor):
    with pytest.raises(HTTPException) as erreur:
        decor.service.get_facture("pas-un-id", decor.admin_a)
    assert erreur.value.status_code == 400


# ---------- liste ----------

def preparer_trois_factures(decor):
    decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    decor.service.create_brouillon(donnees(decor.org_c), decor.admin_a)
    decor.service.create_brouillon(donnees(decor.org_a), decor.admin_b)


def test_un_admin_ne_liste_que_les_factures_de_son_organisme(decor):
    preparer_trois_factures(decor)

    assert len(decor.service.list_factures(decor.admin_a)) == 2
    assert len(decor.service.list_factures(decor.admin_b)) == 1


def test_le_superadmin_liste_tout_et_peut_filtrer_par_emetteur(decor):
    preparer_trois_factures(decor)

    assert len(decor.service.list_factures(decor.super_admin)) == 3
    filtre = decor.service.list_factures(decor.super_admin, emetteur_id=decor.org_b)
    assert len(filtre) == 1
    assert filtre[0]["emetteur_id"] == decor.org_b


def test_le_filtre_emetteur_est_ignore_pour_un_admin(decor):
    preparer_trois_factures(decor)

    resultat = decor.service.list_factures(decor.admin_a, emetteur_id=decor.org_b)
    assert len(resultat) == 2
    for facture in resultat:
        assert facture["emetteur_id"] == decor.org_a


def test_filtre_par_statut(decor):
    preparer_trois_factures(decor)

    assert len(decor.service.list_factures(decor.super_admin, statut=StatutFacture.BROUILLON)) == 3
    assert decor.service.list_factures(decor.super_admin, statut=StatutFacture.EMISE) == []


def test_pagination_et_tri_du_plus_recent_au_plus_ancien(decor):
    preparer_trois_factures(decor)
    maintenant = datetime.now(timezone.utc)
    decalage = 0
    for document in decor.crud.docs.values():
        document["created_at"] = maintenant + timedelta(minutes=decalage)
        decalage += 1

    toutes = decor.service.list_factures(decor.super_admin)
    dates = []
    for facture in toutes:
        dates.append(facture["created_at"])
    assert dates == sorted(dates, reverse=True)

    page = decor.service.list_factures(decor.super_admin, skip=1, limit=1)
    assert len(page) == 1
    assert page[0]["_id"] == toutes[1]["_id"]


# ---------- modification ----------

def test_modification_des_lignes_recalcule_les_totaux(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    modif = FactureUpdate(lignes=[
        ligne("Formation", quantite_centiemes=200, prix=1000, taux=2000),
        ligne("Support", quantite_centiemes=100, prix=500, taux=550),
    ])
    resultat = decor.service.update_brouillon(cree["_id"], modif, decor.admin_a)

    assert len(resultat["lignes"]) == 2
    assert resultat["total_ht_cents"] == 2500
    # 2000 x 20 % = 400 ; 500 x 5,5 % = 27,5 arrondi à 28
    assert resultat["total_tva_cents"] == 428
    assert resultat["total_ttc_cents"] == 2928


def test_modification_d_un_seul_champ_ne_touche_pas_au_reste(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    resultat = decor.service.update_brouillon(
        cree["_id"], FactureUpdate(date_echeance="2026-11-15"), decor.admin_a
    )

    assert resultat["date_echeance"] == "2026-11-15"
    assert resultat["total_ttc_cents"] == 7196
    assert resultat["client_id"] == decor.org_b
    assert resultat["statut"] == "brouillon"
    assert resultat["numero"] is None


def test_une_date_peut_etre_effacee(decor):
    cree = decor.service.create_brouillon(
        donnees(decor.org_b, date_echeance="2026-10-31"), decor.admin_a
    )
    resultat = decor.service.update_brouillon(
        cree["_id"], FactureUpdate(date_echeance=None), decor.admin_a
    )
    assert resultat["date_echeance"] is None


def test_modification_de_la_categorie(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    resultat = decor.service.update_brouillon(
        cree["_id"], FactureUpdate(categorie_operation="mixte"), decor.admin_a
    )
    assert resultat["categorie_operation"] == "mixte"


def test_changement_de_client(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    resultat = decor.service.update_brouillon(
        cree["_id"], FactureUpdate(client_id=decor.org_c), decor.admin_a
    )
    assert resultat["client_id"] == decor.org_c


def test_changement_de_client_vers_l_emetteur_refuse(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    with pytest.raises(ValidationException):
        decor.service.update_brouillon(
            cree["_id"], FactureUpdate(client_id=decor.org_a), decor.admin_a
        )


def test_changement_de_client_vers_un_inconnu_refuse(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    with pytest.raises(ValidationException):
        decor.service.update_brouillon(
            cree["_id"], FactureUpdate(client_id=str(ObjectId())), decor.admin_a
        )


def test_client_et_lignes_ne_peuvent_pas_etre_vides(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    with pytest.raises(ValidationException):
        decor.service.update_brouillon(cree["_id"], FactureUpdate(client_id=None), decor.admin_a)
    with pytest.raises(ValidationException):
        decor.service.update_brouillon(cree["_id"], FactureUpdate(lignes=None), decor.admin_a)


def test_modification_hors_perimetre_est_introuvable(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    with pytest.raises(AppException) as erreur:
        decor.service.update_brouillon(
            cree["_id"], FactureUpdate(date_echeance="2026-11-15"), decor.admin_b
        )
    assert erreur.value.status_code == 404


def inserer_facture_emise(decor, emetteur_id):
    oid = ObjectId()
    decor.crud.docs[oid] = {
        "_id": oid,
        "statut": "emise",
        "numero": "F-2026-001",
        "emetteur_id": emetteur_id,
        "created_at": datetime.now(timezone.utc),
    }
    return str(oid)


def test_une_facture_emise_ne_peut_etre_ni_modifiee_ni_supprimee(decor):
    facture_id = inserer_facture_emise(decor, decor.org_a)

    with pytest.raises(AppException) as erreur:
        decor.service.update_brouillon(facture_id, FactureUpdate(date_echeance="2026-11-15"), decor.admin_a)
    assert erreur.value.status_code == 409

    with pytest.raises(AppException) as erreur:
        decor.service.delete_brouillon(facture_id, decor.admin_a)
    assert erreur.value.status_code == 409

    assert ObjectId(facture_id) in decor.crud.docs


def test_conflit_si_le_statut_change_pendant_la_modification(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    decor.crud.simuler_changement_d_etat = True

    with pytest.raises(AppException) as erreur:
        decor.service.update_brouillon(
            cree["_id"], FactureUpdate(date_echeance="2026-11-15"), decor.admin_a
        )
    assert erreur.value.status_code == 409


# ---------- suppression ----------

def test_suppression_d_un_brouillon(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)

    assert decor.service.delete_brouillon(cree["_id"], decor.admin_a) is None

    with pytest.raises(AppException) as erreur:
        decor.service.get_facture(cree["_id"], decor.admin_a)
    assert erreur.value.status_code == 404


def test_suppression_hors_perimetre_est_introuvable(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    with pytest.raises(AppException) as erreur:
        decor.service.delete_brouillon(cree["_id"], decor.admin_b)
    assert erreur.value.status_code == 404
    assert len(decor.crud.docs) == 1


def test_conflit_si_le_statut_change_pendant_la_suppression(decor):
    cree = decor.service.create_brouillon(donnees(decor.org_b), decor.admin_a)
    decor.crud.simuler_changement_d_etat = True

    with pytest.raises(AppException) as erreur:
        decor.service.delete_brouillon(cree["_id"], decor.admin_a)
    assert erreur.value.status_code == 409
