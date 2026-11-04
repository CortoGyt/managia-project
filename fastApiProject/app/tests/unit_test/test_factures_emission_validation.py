"""Tests de la validation avant émission d'une facture (champs obligatoires de l'émetteur et du client,
dates, pénalités, TVA) et des snapshots d'organisme."""

from datetime import date

import pytest
from app.models.facture_model import SnapshotOrganisme
from app.utils.facture.emission_facture import (
    INDEMNITE_MINIMALE_CENTS,
    construire_snapshot,
    verifier_pret_pour_emission,
)

DATE_EMISSION = date(2026, 10, 1)


def emetteur_complet(**surcharges):
    organisme = {
        "_id": "aaaaaaaaaaaaaaaaaaaaaaaa",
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
        "admin_ids": ["x"],
        "primary_admin_id": "y",
        "created_at": "2026-01-01",
    }
    organisme.update(surcharges)
    return organisme


def client_complet(**surcharges):
    organisme = {
        "_id": "bbbbbbbbbbbbbbbbbbbbbbbb",
        "nom": "Centre Client",
        "adresse": "2 avenue du Centre",
        "code_postal": "44000",
        "ville": "Nantes",
        "contact": "contact@centre.test",
        "siren": "552032534",
        "iban": "FR7630006000011234567890189",
        "bic": "AGRIFRPP",
    }
    organisme.update(surcharges)
    return organisme


def facture_complete(**surcharges):
    facture = {
        "lignes": [{"description": "Formation", "taux_tva_bp": 2000, "total_ht_cents": 10000}],
        "total_ht_cents": 10000,
        "date_prestation": "2026-09-15",
        "date_echeance": "2026-10-31",
        "conditions_paiement": "Paiement à 30 jours",
        "taux_penalites_retard_bp": 1500,
        "indemnite_recouvrement_cents": 4000,
        "mention_tva": None,
    }
    facture.update(surcharges)
    return facture


def verifier(facture=None, emetteur=None, client=None, date_emission=DATE_EMISSION):
    return verifier_pret_pour_emission(
        facture if facture is not None else facture_complete(),
        emetteur if emetteur is not None else emetteur_complet(),
        client if client is not None else client_complet(),
        date_emission,
        "facture",
    )


# ---------- cas nominal ----------

def test_tout_est_en_ordre():
    assert verifier() == {"organismes": [], "facture": []}


# ---------- émetteur ----------

@pytest.mark.parametrize(
    "champ, libelle",
    [
        ("nom", "nom"),
        ("adresse", "adresse"),
        ("code_postal", "code postal"),
        ("ville", "ville"),
        ("contact", "contact"),
        ("siren", "SIREN"),
        ("siret", "SIRET"),
        ("forme_juridique", "forme juridique"),
    ],
)
def test_champ_obligatoire_manquant_chez_l_emetteur(champ, libelle):
    emetteur = emetteur_complet()
    del emetteur[champ]
    resultat = verifier(emetteur=emetteur)
    assert resultat["organismes"] == [f"Organisme émetteur : {libelle} manquant"]
    assert resultat["facture"] == []


def test_une_chaine_vide_ou_blanche_compte_comme_manquante():
    resultat = verifier(emetteur=emetteur_complet(siren="", ville="   "))
    assert "Organisme émetteur : SIREN manquant" in resultat["organismes"]
    assert "Organisme émetteur : ville manquant" in resultat["organismes"]


def test_l_iban_et_le_capital_ne_sont_pas_exiges():
    emetteur = emetteur_complet()
    del emetteur["iban"]
    del emetteur["bic"]
    resultat = verifier(emetteur=emetteur)
    assert resultat == {"organismes": [], "facture": []}


# ---------- client ----------

@pytest.mark.parametrize(
    "champ, libelle",
    [("nom", "nom"), ("adresse", "adresse"), ("code_postal", "code postal"), ("ville", "ville"), ("contact", "contact")],
)
def test_champ_obligatoire_manquant_chez_le_client(champ, libelle):
    client = client_complet()
    del client[champ]
    assert verifier(client=client)["organismes"] == [f"Client : {libelle} manquant"]


def test_siren_du_client_obligatoire_en_france():
    client = client_complet()
    del client["siren"]
    assert verifier(client=client)["organismes"] == ["Client : SIREN manquant"]

    client_france_explicite = client_complet(pays="FR")
    del client_france_explicite["siren"]
    assert verifier(client=client_france_explicite)["organismes"] == ["Client : SIREN manquant"]


def test_siren_du_client_non_exige_a_l_etranger():
    client = client_complet(pays="BE")
    del client["siren"]
    assert verifier(client=client)["organismes"] == []


# ---------- facture : dates ----------

def test_date_de_prestation_manquante_ou_invalide():
    assert verifier(facture_complete(date_prestation=None))["facture"] == ["date de prestation manquante"]
    assert verifier(facture_complete(date_prestation="15/09/2026"))["facture"] == ["date de prestation invalide"]


def test_date_d_echeance_manquante_ou_invalide():
    assert verifier(facture_complete(date_echeance=None))["facture"] == ["date d'échéance manquante"]
    assert verifier(facture_complete(date_echeance="pas une date"))["facture"] == ["date d'échéance invalide"]


def test_echeance_ne_peut_pas_preceder_l_emission():
    resultat = verifier(facture_complete(date_echeance="2026-09-30"))
    assert resultat["facture"] == [
        "la date d'échéance ne peut pas précéder la date d'émission (01/10/2026)"
    ]


def test_echeance_le_jour_de_l_emission_est_acceptee():
    assert verifier(facture_complete(date_echeance="2026-10-01"))["facture"] == []


# ---------- facture : paiement ----------

def test_conditions_de_paiement_manquantes():
    assert verifier(facture_complete(conditions_paiement=None))["facture"] == ["conditions de paiement manquantes"]
    assert verifier(facture_complete(conditions_paiement="  "))["facture"] == ["conditions de paiement manquantes"]


def test_taux_des_penalites_manquant():
    assert verifier(facture_complete(taux_penalites_retard_bp=None))["facture"] == [
        "taux des pénalités de retard manquant"
    ]


def test_indemnite_de_recouvrement_minimale():
    assert INDEMNITE_MINIMALE_CENTS == 4000
    assert verifier(facture_complete(indemnite_recouvrement_cents=4000))["facture"] == []
    assert verifier(facture_complete(indemnite_recouvrement_cents=5000))["facture"] == []

    for valeur in (3999, 0, None):
        resultat = verifier(facture_complete(indemnite_recouvrement_cents=valeur))
        assert resultat["facture"] == [
            "indemnité forfaitaire de recouvrement inférieure au minimum légal de 40,00 €"
        ]


# ---------- facture : lignes et total ----------

def test_total_ht_nul_refuse():
    resultat = verifier(facture_complete(total_ht_cents=0))
    assert "le total HT doit être supérieur à 0" in resultat["facture"]


def test_facture_sans_ligne_refusee():
    resultat = verifier(facture_complete(lignes=[], total_ht_cents=0))
    assert "le document ne comporte aucune ligne" in resultat["facture"]


# ---------- facture : TVA ----------

def test_tva_intracom_exigee_si_une_ligne_est_taxee():
    emetteur = emetteur_complet()
    del emetteur["tva_intracom"]
    resultat = verifier(emetteur=emetteur)
    assert resultat["facture"] == [
        "numéro de TVA intracommunautaire de l'émetteur manquant (requis car la facture comporte de la TVA)"
    ]


def test_mention_d_exoneration_exigee_si_une_ligne_est_a_zero_pour_cent():
    lignes = [{"description": "Formation", "taux_tva_bp": 0, "total_ht_cents": 10000}]
    emetteur = emetteur_complet()
    del emetteur["tva_intracom"]

    resultat = verifier(facture_complete(lignes=lignes), emetteur=emetteur)
    assert resultat["facture"] == [
        "mention d'exonération de TVA manquante (requise car la facture comporte des lignes à 0 %)"
    ]

    avec_mention = facture_complete(lignes=lignes, mention_tva="TVA non applicable, art. 261-4-4° du CGI")
    assert verifier(avec_mention, emetteur=emetteur)["facture"] == []


def test_cas_mixte_exige_les_deux():
    lignes = [
        {"description": "Formation", "taux_tva_bp": 2000, "total_ht_cents": 10000},
        {"description": "Support", "taux_tva_bp": 0, "total_ht_cents": 5000},
    ]
    emetteur = emetteur_complet()
    del emetteur["tva_intracom"]

    resultat = verifier(facture_complete(lignes=lignes, total_ht_cents=15000), emetteur=emetteur)
    assert len(resultat["facture"]) == 2


# ---------- agrégation ----------

def test_tous_les_problemes_sont_listes_d_un_coup():
    emetteur = emetteur_complet(siren="")
    facture = facture_complete(date_echeance=None, conditions_paiement=None)
    client = client_complet(ville="")

    resultat = verifier(facture=facture, emetteur=emetteur, client=client)

    assert len(resultat["organismes"]) == 2
    assert len(resultat["facture"]) == 2


# ---------- snapshots ----------

def test_snapshot_de_l_emetteur_contient_les_coordonnees_bancaires():
    snapshot = construire_snapshot(emetteur_complet(), est_emetteur=True)

    assert snapshot["organism_id"] == "aaaaaaaaaaaaaaaaaaaaaaaa"
    assert snapshot["nom"] == "Ecole Emettrice"
    assert snapshot["siren"] == "443061841"
    assert snapshot["iban"] == "FR7630006000011234567890189"
    assert snapshot["bic"] == "AGRIFRPP"
    assert snapshot["numero_declaration_activite"] == "11750000000"


def test_snapshot_du_client_n_a_ni_iban_ni_bic():
    snapshot = construire_snapshot(client_complet(), est_emetteur=False)

    assert snapshot["nom"] == "Centre Client"
    assert snapshot["siren"] == "552032534"
    assert "iban" not in snapshot
    assert "bic" not in snapshot
    assert "numero_declaration_activite" not in snapshot


def test_snapshot_ne_copie_aucune_donnee_interne():
    snapshot = construire_snapshot(emetteur_complet(), est_emetteur=True)

    for interdit in ("_id", "admin_ids", "primary_admin_id", "created_at"):
        assert interdit not in snapshot


def test_pays_par_defaut_dans_le_snapshot():
    assert construire_snapshot(emetteur_complet(), est_emetteur=True)["pays"] == "FR"
    assert construire_snapshot(client_complet(pays="BE"), est_emetteur=False)["pays"] == "BE"


def test_les_champs_absents_ne_sont_pas_inventes():
    snapshot = construire_snapshot(client_complet(), est_emetteur=False)
    assert "capital_social_cents" not in snapshot
    assert "ville_rcs" not in snapshot
    assert "tva_intracom" not in snapshot


def test_l_identifiant_est_converti_en_chaine():
    class FauxObjectId:
        def __str__(self):
            return "cccccccccccccccccccccccc"

    snapshot = construire_snapshot(client_complet(_id=FauxObjectId()), est_emetteur=False)
    assert snapshot["organism_id"] == "cccccccccccccccccccccccc"


def test_le_snapshot_respecte_le_modele_d_affichage():
    # SnapshotOrganisme interdit les champs supplémentaires : la liste blanche doit en être un sous-ensemble.
    SnapshotOrganisme(**construire_snapshot(emetteur_complet(), est_emetteur=True))
    SnapshotOrganisme(**construire_snapshot(client_complet(), est_emetteur=False))
