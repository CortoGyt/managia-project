"""Tests des modèles de facture : lignes, création, modification, transitions de statut, affichage et
snapshots."""

import pytest
from app.models.facture_model import (
    MAX_LIGNES,
    TAUX_TVA_AUTORISES_BP,
    TRANSITIONS_STATUT,
    CategorieOperation,
    FactureCreate,
    FactureDisplay,
    FactureUpdate,
    LigneFactureCreate,
    StatutFacture,
    TypeDocument,
)
from pydantic import ValidationError

CLIENT_ID = "64b7f0c2a1b2c3d4e5f60718"


def ligne_valide(**surcharges):
    donnees = {
        "description": "Formation Python",
        "quantite_centiemes": 100,
        "prix_unitaire_ht_cents": 50000,
        "taux_tva_bp": 2000,
    }
    donnees.update(surcharges)
    return donnees


def facture_valide(**surcharges):
    donnees = {"client_id": CLIENT_ID, "lignes": [ligne_valide()]}
    donnees.update(surcharges)
    return donnees


# ---------- LigneFactureCreate ----------

def test_ligne_valide():
    ligne = LigneFactureCreate(**ligne_valide())
    assert ligne.quantite_centiemes == 100


def test_description_est_nettoyee():
    ligne = LigneFactureCreate(**ligne_valide(description="  Formation  "))
    assert ligne.description == "Formation"


@pytest.mark.parametrize("description", ["", "   ", "x" * 201])
def test_description_invalide_refusee(description):
    with pytest.raises(ValidationError):
        LigneFactureCreate(**ligne_valide(description=description))


@pytest.mark.parametrize("quantite", [0, -1, 10_000_001])
def test_quantite_invalide_refusee(quantite):
    with pytest.raises(ValidationError):
        LigneFactureCreate(**ligne_valide(quantite_centiemes=quantite))


def test_prix_zero_autorise_mais_pas_negatif():
    assert LigneFactureCreate(**ligne_valide(prix_unitaire_ht_cents=0)).prix_unitaire_ht_cents == 0
    with pytest.raises(ValidationError):
        LigneFactureCreate(**ligne_valide(prix_unitaire_ht_cents=-1))


def test_un_float_decimal_n_est_pas_accepte_comme_prix():
    with pytest.raises(ValidationError):
        LigneFactureCreate(**ligne_valide(prix_unitaire_ht_cents=12.5))


@pytest.mark.parametrize("taux", list(TAUX_TVA_AUTORISES_BP))
def test_taux_autorises(taux):
    assert LigneFactureCreate(**ligne_valide(taux_tva_bp=taux)).taux_tva_bp == taux


@pytest.mark.parametrize("taux", [1, 1999, 2500, -1])
def test_taux_non_autorises_refuses(taux):
    with pytest.raises(ValidationError):
        LigneFactureCreate(**ligne_valide(taux_tva_bp=taux))


def test_un_total_ne_peut_pas_etre_impose_par_le_client():
    with pytest.raises(ValidationError):
        LigneFactureCreate(**ligne_valide(total_ht_cents=1))


# ---------- FactureCreate ----------

def test_creation_minimale():
    facture = FactureCreate(**facture_valide())
    assert facture.client_id == CLIENT_ID
    assert facture.emetteur_id is None
    assert facture.categorie_operation is None


def test_creation_sans_ligne_refusee():
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(lignes=[]))


def test_creation_avec_trop_de_lignes_refusee():
    lignes = []
    for _ in range(MAX_LIGNES + 1):
        lignes.append(ligne_valide())
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(lignes=lignes))


def test_creation_avec_le_maximum_de_lignes_acceptee():
    lignes = []
    for _ in range(MAX_LIGNES):
        lignes.append(ligne_valide())
    assert len(FactureCreate(**facture_valide(lignes=lignes)).lignes) == MAX_LIGNES


@pytest.mark.parametrize("client_id", ["mon-client", "", "123", CLIENT_ID + "0"])
def test_client_id_invalide_refuse(client_id):
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(client_id=client_id))


def test_emetteur_id_invalide_refuse():
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(emetteur_id="pas-un-id"))


def test_champ_inconnu_refuse_a_la_creation():
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(total_ttc_cents=100))
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(statut="emise"))
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(numero="F-2026-001"))


def test_dates_lues_depuis_des_chaines_iso():
    facture = FactureCreate(**facture_valide(date_prestation="2026-10-01", date_echeance="2026-10-31"))
    assert facture.date_prestation.isoformat() == "2026-10-01"
    assert facture.date_echeance.isoformat() == "2026-10-31"


def test_date_invalide_refusee():
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(date_echeance="31/10/2026"))


def test_categorie_operation_valide_et_invalide():
    facture = FactureCreate(**facture_valide(categorie_operation="mixte"))
    assert facture.categorie_operation == CategorieOperation.MIXTE
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(categorie_operation="autre"))


def test_indemnite_et_penalites_bornees():
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(indemnite_recouvrement_cents=-1))
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(indemnite_recouvrement_cents=100_001))
    with pytest.raises(ValidationError):
        FactureCreate(**facture_valide(taux_penalites_retard_bp=10001))


# ---------- FactureUpdate ----------

def test_modification_vide_refusee():
    with pytest.raises(ValidationError):
        FactureUpdate()


def test_modification_partielle_acceptee():
    modif = FactureUpdate(date_echeance="2026-11-15")
    assert modif.model_dump(exclude_unset=True) == {"date_echeance": modif.date_echeance}
    assert modif.lignes is None


def test_modification_avec_lignes_vides_refusee():
    with pytest.raises(ValidationError):
        FactureUpdate(lignes=[])


def test_modification_ne_peut_pas_changer_statut_ou_numero():
    with pytest.raises(ValidationError):
        FactureUpdate(statut="payee")
    with pytest.raises(ValidationError):
        FactureUpdate(numero="F-2026-999")


# ---------- statuts ----------

def test_transitions_autorisees():
    assert TRANSITIONS_STATUT[StatutFacture.BROUILLON] == (StatutFacture.EMISE,)
    assert StatutFacture.PAYEE in TRANSITIONS_STATUT[StatutFacture.EMISE]
    assert StatutFacture.ANNULEE in TRANSITIONS_STATUT[StatutFacture.EMISE]


def test_statuts_terminaux():
    assert TRANSITIONS_STATUT[StatutFacture.PAYEE] == ()
    assert TRANSITIONS_STATUT[StatutFacture.ANNULEE] == ()


def test_tous_les_statuts_ont_une_entree_de_transition():
    for statut in StatutFacture:
        assert statut in TRANSITIONS_STATUT


def test_on_ne_peut_pas_revenir_a_brouillon():
    for statut in StatutFacture:
        assert StatutFacture.BROUILLON not in TRANSITIONS_STATUT[statut]


# ---------- FactureDisplay ----------

def document_brouillon():
    return {
        "_id": "64b7f0c2a1b2c3d4e5f60999",
        "type": "facture",
        "statut": "brouillon",
        "numero": None,
        "emetteur_id": "64b7f0c2a1b2c3d4e5f60001",
        "client_id": CLIENT_ID,
        "lignes": [
            {
                "description": "Formation Python",
                "quantite_centiemes": 100,
                "prix_unitaire_ht_cents": 50000,
                "taux_tva_bp": 2000,
                "total_ht_cents": 50000,
            }
        ],
        "total_ht_cents": 50000,
        "detail_tva": [{"taux_bp": 2000, "base_ht_cents": 50000, "montant_tva_cents": 10000}],
        "total_tva_cents": 10000,
        "total_ttc_cents": 60000,
        "date_prestation": "2026-10-01",
        "created_at": "2026-10-01T09:00:00+00:00",
    }


def test_affichage_depuis_un_document_mongo():
    facture = FactureDisplay(**document_brouillon())
    assert facture.id == document_brouillon()["_id"]
    assert facture.type == TypeDocument.FACTURE
    assert facture.statut == StatutFacture.BROUILLON
    assert facture.numero is None
    assert facture.date_prestation.isoformat() == "2026-10-01"
    assert facture.emetteur is None


def test_affichage_facture_emise_avec_snapshots():
    document = document_brouillon()
    document["statut"] = "emise"
    document["numero"] = "F-2026-001"
    document["emetteur"] = {
        "organism_id": "64b7f0c2a1b2c3d4e5f60001",
        "nom": "Ecole A",
        "adresse": "1 rue des Ecoles",
        "code_postal": "35000",
        "ville": "Rennes",
        "contact": "contact@ecole-a.fr",
        "siren": "552032534",
        "iban": "FR7630006000011234567890189",
    }
    document["client"] = {
        "organism_id": CLIENT_ID,
        "nom": "Centre B",
        "adresse": "2 avenue du Centre",
        "code_postal": "44000",
        "ville": "Nantes",
        "contact": "contact@centre-b.fr",
        "siren": "443061841",
    }
    facture = FactureDisplay(**document)
    assert facture.numero == "F-2026-001"
    assert facture.emetteur.siren == "552032534"
    assert facture.client.iban is None


def test_snapshot_refuse_les_champs_internes():
    document = document_brouillon()
    document["client"] = {
        "organism_id": CLIENT_ID,
        "nom": "Centre B",
        "adresse": "2 avenue du Centre",
        "code_postal": "44000",
        "ville": "Nantes",
        "contact": "contact@centre-b.fr",
        "admin_ids": ["x"],
    }
    with pytest.raises(ValidationError):
        FactureDisplay(**document)
