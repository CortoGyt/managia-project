"""Tests unitaires de la facturation mensuelle de la consommation : brouillons générés depuis le registre."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from app.core.exceptions import AppException, ValidationException
from app.models.reglages_model import ReglagesEffectifs
from app.services import facturation_consommation_service as module_service
from app.services.base import ServiceBase
from app.services.facturation_consommation_service import FacturationConsommationService
from app.utils.facture.facture_calculs import calculer_facture
from pymongo.errors import DuplicateKeyError

USD = 1_000_000
EMETTEUR = "aaaaaaaaaaaaaaaaaaaaaaaa"
ORG_A = "bbbbbbbbbbbbbbbbbbbbbbbb"
ORG_B = "cccccccccccccccccccccccc"
AUJOURD_HUI = date(2026, 11, 5)
PERIODE = "2026-10"


def groupe(organism_id, modele, cout_usd, type_ligne="text", appels=1, tokens_in=100, tokens_out=50, sans_cout=0):
    return {
        "organism_id": organism_id,
        "type": type_ligne,
        "modelused": modele,
        "appels": appels,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd_micros": int(cout_usd * USD),
        "lignes_sans_cout": sans_cout,
    }


class RegistreFactice:
    def __init__(self):
        self.groupes = []
        self.reservations = {}
        self.demandes = []

    def agreger_pour_facturation(self, debut, fin):
        self.demandes.append((debut, fin))
        return self.groupes

    def reservations_ouvertes_par_organisme(self, fin):
        return self.reservations


class FacturesFactices:
    def __init__(self):
        self.existantes = {}
        self.index_cree = 0

    def assurer_index_consommation(self):
        self.index_cree += 1

    def obtenir_facture_consommation(self, emetteur_id, client_id, periode):
        return self.existantes.get((emetteur_id, client_id, periode))


class OrganismesFactices:
    def __init__(self):
        self.documents = {
            EMETTEUR: {"_id": EMETTEUR, "nom": "Plateforme"},
            ORG_A: {"_id": ORG_A, "nom": "Organisme A"},
            ORG_B: {"_id": ORG_B, "nom": "Organisme B"},
        }

    def obtenir_organisme(self, organisme_id):
        return self.documents.get(organisme_id)


class ReglagesCrudFactice:
    def __init__(self):
        self.documents = {"facturation": {"emetteur_id": EMETTEUR}}
        self.ecritures = []

    def obtenir_document(self, id_document):
        return self.documents.get(id_document)

    def modifier(self, id_document, a_definir, a_retirer, par):
        self.ecritures.append((id_document, a_definir, par))
        self.documents[id_document] = dict(a_definir)


class ReglagesFactices:
    def __init__(self):
        self.par_organisme = {}

    def obtenir_effectifs(self, organism_id):
        valeurs = self.par_organisme.get(organism_id, {})
        return ReglagesEffectifs(
            taux_usd_eur_micros=valeurs.get("taux", 1_000_000),
            marge_bp=valeurs.get("marge", 0),
            plafond_organisme_centimes=2000,
            plafond_utilisateur_centimes=2000,
        )


class ServiceFacturesFactice:
    def __init__(self):
        self.appels = []
        self.erreurs = {}

    def creer_brouillon(self, donnees, current_user, champs_supplementaires=None):
        if donnees.client_id in self.erreurs:
            raise self.erreurs[donnees.client_id]
        self.appels.append((donnees, current_user, champs_supplementaires))
        lignes = []
        for ligne in donnees.lignes:
            lignes.append(
                {
                    "description": ligne.description,
                    "quantite_centiemes": ligne.quantite_centiemes,
                    "prix_unitaire_ht_cents": ligne.prix_unitaire_ht_cents,
                    "taux_tva_bp": ligne.taux_tva_bp,
                }
            )
        calcul = calculer_facture(lignes)
        return {
            "_id": f"facture-{donnees.client_id[:3]}",
            "total_ht_cents": calcul["total_ht_cents"],
            "total_ttc_cents": calcul["total_ttc_cents"],
        }


@pytest.fixture
def decor(monkeypatch):
    elements = SimpleNamespace(
        registre=RegistreFactice(),
        factures=FacturesFactices(),
        organismes=OrganismesFactices(),
        reglages_crud=ReglagesCrudFactice(),
        reglages=ReglagesFactices(),
        service_factures=ServiceFacturesFactice(),
    )
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr(module_service, "ConsommationCRUD", lambda: elements.registre)
    monkeypatch.setattr(module_service, "FactureCRUD", lambda: elements.factures)
    monkeypatch.setattr(module_service, "OrganismeCRUD", lambda: elements.organismes)
    monkeypatch.setattr(module_service, "ReglagesCRUD", lambda: elements.reglages_crud)
    monkeypatch.setattr(module_service, "ReglagesService", lambda: elements.reglages)
    monkeypatch.setattr(module_service, "FactureService", lambda: elements.service_factures)
    elements.service = FacturationConsommationService()
    elements.utilisateur = SimpleNamespace(email="super@test.local", roles=["SuperAdmin"])
    return elements


def generer(decor, periode=PERIODE):
    return decor.service.generer_brouillons(periode, decor.utilisateur, aujourd_hui=AUJOURD_HUI)


class TestBornesDeLaPeriode:
    def test_mois_termine_borne_utc(self):
        debut, fin, dernier_jour = FacturationConsommationService.bornes_de_la_periode(PERIODE, AUJOURD_HUI)
        assert debut == datetime(2026, 10, 1, tzinfo=timezone.utc)
        assert fin == datetime(2026, 11, 1, tzinfo=timezone.utc)
        assert dernier_jour == date(2026, 10, 31)

    def test_changement_d_annee(self):
        _, fin, dernier_jour = FacturationConsommationService.bornes_de_la_periode("2026-12", date(2027, 1, 3))
        assert fin == datetime(2027, 1, 1, tzinfo=timezone.utc)
        assert dernier_jour == date(2026, 12, 31)

    def test_mois_courant_refuse(self):
        with pytest.raises(ValidationException) as erreur:
            FacturationConsommationService.bornes_de_la_periode("2026-11", AUJOURD_HUI)
        assert erreur.value.message == "Le mois 2026-11 n'est pas terminé : on ne facture qu'un mois révolu"

    def test_mois_futur_refuse(self):
        with pytest.raises(ValidationException) as erreur:
            FacturationConsommationService.bornes_de_la_periode("2027-02", AUJOURD_HUI)
        assert erreur.value.message == "Le mois 2027-02 n'est pas terminé : on ne facture qu'un mois révolu"


class TestCalculDesLignes:
    def test_prix_fige_avec_taux_et_marge(self):
        # 1,5 USD x 0,90 x 1,10 = 1,485 EUR -> 149 centimes
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "gpt-4", 1.5)], taux_usd_eur_micros=900_000, marge_bp=1000
        )
        assert len(resultat["lignes_facture"]) == 1
        assert resultat["lignes_facture"][0]["montant_cents"] == 149
        assert resultat["cout_usd_micros"] == 1_500_000

    def test_lignes_triees_par_montant_decroissant(self):
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "petit", 1), groupe(ORG_A, "gros", 5), groupe(ORG_A, "moyen", 3)], USD, 0
        )
        montants = []
        for ligne in resultat["lignes_facture"]:
            montants.append(ligne["montant_cents"])
        assert montants == [500, 300, 100]

    def test_montant_arrondi_a_zero_centime_ecarte(self):
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "minuscule", 0.004), groupe(ORG_A, "normal", 1)], USD, 0
        )
        assert len(resultat["lignes_facture"]) == 1
        assert resultat["lignes_facture"][0]["description"] == "Texte normal : 1 appel(s), 150 tokens"

    def test_description_texte_avec_tokens(self):
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "gpt-4", 1, appels=3, tokens_in=1000, tokens_out=500)], USD, 0
        )
        assert resultat["lignes_facture"][0]["description"] == "Texte gpt-4 : 3 appel(s), 1500 tokens"

    def test_description_video_sans_tokens(self):
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "video-gen", 2, type_ligne="video", tokens_in=0, tokens_out=0)], USD, 0
        )
        assert resultat["lignes_facture"][0]["description"] == "Vidéo video-gen : 1 appel(s)"

    def test_comparaison_a_son_libelle(self):
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "gpt-4", 1, type_ligne="comparison")], USD, 0
        )
        assert resultat["lignes_facture"][0]["description"] == "Comparaison gpt-4 : 1 appel(s), 150 tokens"

    def test_au_dela_de_la_limite_les_plus_petits_sont_regroupes(self):
        groupes = []
        for numero in range(53):
            groupes.append(groupe(ORG_A, f"modele-{numero:02d}", 1 + numero))
        resultat = FacturationConsommationService.calculer_lignes(groupes, USD, 0)
        lignes = resultat["lignes_facture"]
        assert len(lignes) == 50
        assert lignes[-1]["description"] == "Autres modèles (4) : 4 appel(s)"
        # Les 4 plus petits : 1 + 2 + 3 + 4 USD = 10 EUR
        assert lignes[-1]["montant_cents"] == 1000
        total = 0
        for ligne in lignes:
            total += ligne["montant_cents"]
        # Rien n'est perdu au regroupement : 1 + 2 + ... + 53 = 1 431 USD, soit 143 100 centimes au taux 1:1
        assert total == 143_100

    def test_compte_les_appels_et_les_lignes_sans_cout(self):
        resultat = FacturationConsommationService.calculer_lignes(
            [groupe(ORG_A, "a", 1, appels=2, sans_cout=1), groupe(ORG_A, "b", 2, appels=3)], USD, 0
        )
        assert resultat["appels"] == 5
        assert resultat["lignes_sans_cout"] == 1


class TestGenerationDesBrouillons:
    def test_emetteur_non_defini_refuse(self, decor):
        decor.reglages_crud.documents = {}
        with pytest.raises(ValidationException) as erreur:
            generer(decor)
        assert erreur.value.message == (
            "Aucun organisme émetteur n'est défini pour les factures de consommation (PUT /reglages/facturation)"
        )

    def test_cree_un_brouillon_par_organisme(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 2), groupe(ORG_B, "gpt-4", 3)]
        compte_rendu = generer(decor)
        assert len(compte_rendu["crees"]) == 2
        clients = []
        for donnees, _, _ in decor.service_factures.appels:
            clients.append(donnees.client_id)
        assert sorted(clients) == [ORG_A, ORG_B]
        assert decor.factures.index_cree == 1

    def test_contenu_du_brouillon(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 2)]
        decor.reglages.par_organisme[ORG_A] = {"taux": 900_000, "marge": 2000}
        generer(decor)
        donnees, utilisateur, champs = decor.service_factures.appels[0]
        assert donnees.emetteur_id == EMETTEUR
        assert donnees.date_prestation == date(2026, 10, 31)
        assert donnees.lignes[0].quantite_centiemes == 100
        assert donnees.lignes[0].taux_tva_bp == 2000
        # 2 USD x 0,90 x 1,20 = 2,16 EUR
        assert donnees.lignes[0].prix_unitaire_ht_cents == 216
        assert utilisateur is decor.utilisateur
        assert champs["source"] == "consommation"
        assert champs["periode_facturation"] == PERIODE
        assert champs["consommation"]["taux_usd_eur_micros"] == 900_000
        assert champs["consommation"]["marge_bp"] == 2000
        assert champs["consommation"]["cout_usd_micros"] == 2_000_000

    def test_totaux_du_compte_rendu(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 10)]
        compte_rendu = generer(decor)
        cree = compte_rendu["crees"][0]
        assert cree["total_ht_cents"] == 1000
        assert cree["total_ttc_cents"] == 1200
        assert cree["nom"] == "Organisme A"

    def test_la_periode_demandee_au_registre(self, decor):
        generer(decor)
        debut, fin = decor.registre.demandes[0]
        assert debut == datetime(2026, 10, 1, tzinfo=timezone.utc)
        assert fin == datetime(2026, 11, 1, tzinfo=timezone.utc)

    def test_organisme_deja_facture_n_est_pas_refacture(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 2)]
        decor.factures.existantes[(EMETTEUR, ORG_A, PERIODE)] = {"_id": "deja", "statut": "emise"}
        compte_rendu = generer(decor)
        assert compte_rendu["crees"] == []
        assert compte_rendu["deja_factures"][0]["facture_id"] == "deja"
        assert decor.service_factures.appels == []

    def test_doublon_detecte_par_l_index(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 2)]
        decor.service_factures.erreurs[ORG_A] = DuplicateKeyError("doublon")
        compte_rendu = generer(decor)
        assert compte_rendu["crees"] == []
        assert compte_rendu["deja_factures"][0]["organism_id"] == ORG_A

    def test_l_emetteur_ne_se_facture_pas_lui_meme(self, decor):
        decor.registre.groupes = [groupe(EMETTEUR, "gpt-4", 2)]
        compte_rendu = generer(decor)
        assert compte_rendu["crees"] == []
        assert compte_rendu["ignores"][0] == {
            "organism_id": EMETTEUR,
            "raison": "organisme émetteur : il ne se facture pas lui-même",
        }

    def test_organisme_supprime_ignore(self, decor):
        decor.registre.groupes = [groupe("dddddddddddddddddddddddd", "gpt-4", 2)]
        compte_rendu = generer(decor)
        assert compte_rendu["ignores"][0]["raison"] == "organisme introuvable"

    def test_aucun_montant_facturable_ignore(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 0, sans_cout=2)]
        compte_rendu = generer(decor)
        assert compte_rendu["crees"] == []
        assert compte_rendu["ignores"][0]["raison"] == "aucun montant facturable"

    def test_une_erreur_n_arrete_pas_les_autres_organismes(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 2), groupe(ORG_B, "gpt-4", 3)]
        decor.service_factures.erreurs[ORG_A] = AppException("Client introuvable", 400)
        compte_rendu = generer(decor)
        assert len(compte_rendu["crees"]) == 1
        assert compte_rendu["crees"][0]["organism_id"] == ORG_B
        assert compte_rendu["ignores"][0]["organism_id"] == ORG_A
        assert compte_rendu["ignores"][0]["raison"] == "Client introuvable"

    def test_signale_lignes_sans_cout_et_reservations(self, decor):
        decor.registre.groupes = [groupe(ORG_A, "gpt-4", 2, appels=4, sans_cout=1)]
        decor.registre.reservations = {ORG_A: 2}
        compte_rendu = generer(decor)
        cree = compte_rendu["crees"][0]
        assert cree["lignes_sans_cout"] == 1
        assert cree["reservations_ouvertes"] == 2
        assert cree["appels"] == 4


class TestEmetteur:
    def test_lecture_avec_nom(self, decor):
        assert decor.service.obtenir_emetteur() == {"emetteur_id": EMETTEUR, "nom": "Plateforme"}

    def test_lecture_non_defini(self, decor):
        decor.reglages_crud.documents = {}
        assert decor.service.obtenir_emetteur() == {"emetteur_id": None, "nom": None}

    def test_definition(self, decor):
        decor.reglages_crud.documents = {}
        resultat = decor.service.definir_emetteur(ORG_A, "super@test.local")
        assert resultat["emetteur_id"] == ORG_A
        assert decor.reglages_crud.ecritures == [("facturation", {"emetteur_id": ORG_A}, "super@test.local")]

    def test_definition_organisme_introuvable(self, decor):
        with pytest.raises(ValidationException) as erreur:
            decor.service.definir_emetteur("eeeeeeeeeeeeeeeeeeeeeeee", "super@test.local")
        assert erreur.value.message == "Organisme émetteur introuvable"
        assert decor.reglages_crud.ecritures == []
