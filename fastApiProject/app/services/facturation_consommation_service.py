"""Facturation mensuelle de la consommation : génération des BROUILLONS de facture à partir du registre.

Règles :
- on ne facture qu'un mois terminé, sur les lignes finalisées dont la date de finalisation tombe dans ce mois
  (mois calendaire UTC) ; une vidéo réglée le mois suivant est facturée le mois suivant ;
- une réservation encore ouverte, une ligne dont le fournisseur n'a pas renvoyé de coût : jamais facturées, mais
  signalées dans le compte rendu ;
- le prix de chaque ligne est figé à la création du brouillon : coût USD x taux x (1 + marge) de l'organisme,
  converti en euros et arrondi au centime ; le taux et la marge utilisés sont conservés dans le brouillon ;
- une ligne de facture par modèle (au-delà de la limite de lignes d'une facture, les plus petits montants sont
  regroupés en « Autres modèles ») ;
- un seul brouillon ou facture par émetteur, client et période : relancer la génération ne crée aucun doublon ;
- aucune facture n'est émise : l'émission reste un geste volontaire sur chaque brouillon.
"""

from datetime import date, datetime, time, timedelta, timezone

from app.core.exceptions import AppException, ValidationException
from app.core.logger import get_logger
from app.crud.consommation_crud import ConsommationCRUD
from app.crud.facture_crud import FactureCRUD
from app.crud.organismes_crud import OrganismeCRUD
from app.crud.reglages_crud import ReglagesCRUD
from app.models.consommation_model import TypeConsommation
from app.models.facturation_consommation_model import (
    ID_DOCUMENT_FACTURATION,
    TAUX_TVA_CONSOMMATION_BP,
)
from app.models.facture_model import (
    MAX_LIGNES,
    CategorieOperation,
    FactureCreate,
    LigneFactureCreate,
)
from app.models.users_model import UserDisplay
from app.services.base import ServiceBase
from app.services.facture_service import FactureService
from app.services.reglages_service import ReglagesService
from app.utils.calendar_utils import get_current_calendar_month
from app.utils.monnaie_utils import micro_euros_vers_centimes, prix_en_micro_euros
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = get_logger(__name__)

LIBELLES_TYPE = {
    TypeConsommation.TEXT.value: "Texte",
    TypeConsommation.IMAGE.value: "Image",
    TypeConsommation.VIDEO.value: "Vidéo",
    TypeConsommation.COMPARISON.value: "Comparaison",
}
LONGUEUR_MAX_DESCRIPTION = 200


class FacturationConsommationService(ServiceBase):
    """Génère, pour un mois terminé, un brouillon de facture par organisme consommateur."""

    def __init__(self):
        super().__init__()
        self.registre = ConsommationCRUD()
        self.factures = FactureCRUD()
        self.organismes = OrganismeCRUD()
        self.reglages_crud = ReglagesCRUD()
        self.reglages = ReglagesService()
        self.service_factures = FactureService()

    # ------------------------------------------------------------------
    # Organisme émetteur
    # ------------------------------------------------------------------

    def get_emetteur(self) -> dict:
        """Organisme émetteur des factures de consommation, ou {"emetteur_id": None} s'il n'est pas défini."""
        document = self.reglages_crud.get_document(ID_DOCUMENT_FACTURATION) or {}
        emetteur_id = document.get("emetteur_id")
        if not emetteur_id:
            return {"emetteur_id": None, "nom": None}
        organisme = self.organismes.get_organisme(emetteur_id)
        nom = None
        if organisme is not None:
            nom = organisme.get("nom") or organisme.get("name")
        return {"emetteur_id": emetteur_id, "nom": nom}

    def definir_emetteur(self, emetteur_id: str, par: str) -> dict:
        organisme = self.organismes.get_organisme(emetteur_id)
        if organisme is None:
            raise ValidationException("Organisme émetteur introuvable")
        self.reglages_crud.modifier(ID_DOCUMENT_FACTURATION, {"emetteur_id": emetteur_id}, [], par)
        logger.info(f"[FACTURATION] Organisme émetteur des factures de consommation défini par {par} : {emetteur_id}")
        return self.get_emetteur()

    # ------------------------------------------------------------------
    # Génération
    # ------------------------------------------------------------------

    @staticmethod
    def bornes_de_la_periode(periode: str, aujourd_hui: date | None = None) -> tuple[datetime, datetime, date]:
        """(début inclus, fin exclue, dernier jour) du mois AAAA-MM, qui doit être terminé."""
        annee = int(periode[:4])
        mois = int(periode[5:7])
        premier_du_mois, premier_du_mois_suivant = get_current_calendar_month(date(annee, mois, 1))
        reference = aujourd_hui or datetime.now(timezone.utc).date()
        premier_du_mois_courant, _ = get_current_calendar_month(reference)
        if premier_du_mois >= premier_du_mois_courant:
            raise ValidationException(
                f"Le mois {periode} n'est pas terminé : on ne facture qu'un mois révolu"
            )
        debut = datetime.combine(premier_du_mois, time.min, tzinfo=timezone.utc)
        fin = datetime.combine(premier_du_mois_suivant, time.min, tzinfo=timezone.utc)
        return debut, fin, premier_du_mois_suivant - timedelta(days=1)

    def generer_brouillons(
        self, periode: str, current_user: UserDisplay, aujourd_hui: date | None = None
    ) -> dict:
        """Crée un brouillon de facture par organisme ayant consommé sur la période. Renvoie un compte rendu."""
        emetteur_id = self.get_emetteur()["emetteur_id"]
        if not emetteur_id:
            raise ValidationException(
                "Aucun organisme émetteur n'est défini pour les factures de consommation (PUT /reglages/facturation)"
            )
        debut, fin, dernier_jour = self.bornes_de_la_periode(periode, aujourd_hui)

        try:
            self.factures.assurer_index_consommation()
        except PyMongoError as erreur:
            logger.warning(f"[FACTURATION] Index d'unicité non créé, contrôle applicatif seul : {erreur}")

        lignes_registre = self.registre.agreger_pour_facturation(debut, fin)
        reservations = self.registre.reservations_ouvertes_par_organisme(fin)
        par_organisme = self._regrouper_par_organisme(lignes_registre)

        compte_rendu = {
            "periode": periode,
            "emetteur_id": emetteur_id,
            "crees": [],
            "deja_factures": [],
            "ignores": [],
            "reservations_ouvertes": reservations,
        }
        for organism_id in sorted(par_organisme.keys()):
            self._traiter_organisme(
                organism_id,
                par_organisme[organism_id],
                reservations.get(organism_id, 0),
                emetteur_id,
                periode,
                debut,
                fin,
                dernier_jour,
                current_user,
                compte_rendu,
            )
        logger.info(
            f"[FACTURATION] Période {periode} par {current_user.email} : {len(compte_rendu['crees'])} brouillon(s) créé(s), "
            f"{len(compte_rendu['deja_factures'])} déjà facturé(s), {len(compte_rendu['ignores'])} ignoré(s)"
        )
        return compte_rendu

    @staticmethod
    def _regrouper_par_organisme(lignes_registre: list) -> dict:
        resultat = {}
        for ligne in lignes_registre:
            organism_id = ligne["organism_id"]
            if organism_id not in resultat:
                resultat[organism_id] = []
            resultat[organism_id].append(ligne)
        return resultat

    def _traiter_organisme(
        self,
        organism_id: str,
        lignes: list,
        reservations_ouvertes: int,
        emetteur_id: str,
        periode: str,
        debut: datetime,
        fin: datetime,
        dernier_jour: date,
        current_user: UserDisplay,
        compte_rendu: dict,
    ) -> None:
        if organism_id == emetteur_id:
            compte_rendu["ignores"].append(
                {"organism_id": organism_id, "raison": "organisme émetteur : il ne se facture pas lui-même"}
            )
            return
        organisme = self.organismes.get_organisme(organism_id)
        if organisme is None:
            compte_rendu["ignores"].append({"organism_id": organism_id, "raison": "organisme introuvable"})
            return
        nom = organisme.get("nom") or organisme.get("name")

        existante = self.factures.get_facture_consommation(emetteur_id, organism_id, periode)
        if existante is not None:
            compte_rendu["deja_factures"].append(
                {"organism_id": organism_id, "nom": nom, "facture_id": str(existante["_id"]), "statut": existante.get("statut")}
            )
            return

        reglages = self.reglages.get_effectifs(organism_id)
        calcul = self.calculer_lignes(lignes, reglages.taux_usd_eur_micros, reglages.marge_bp)
        if not calcul["lignes_facture"]:
            compte_rendu["ignores"].append({"organism_id": organism_id, "nom": nom, "raison": "aucun montant facturable"})
            return

        lignes_saisies = []
        for ligne in calcul["lignes_facture"]:
            lignes_saisies.append(
                LigneFactureCreate(
                    description=ligne["description"],
                    quantite_centiemes=100,
                    prix_unitaire_ht_cents=ligne["montant_cents"],
                    taux_tva_bp=TAUX_TVA_CONSOMMATION_BP,
                )
            )
        donnees = FactureCreate(
            client_id=organism_id,
            emetteur_id=emetteur_id,
            lignes=lignes_saisies,
            date_prestation=dernier_jour,
            categorie_operation=CategorieOperation.PRESTATION_SERVICES,
        )
        champs_supplementaires = {
            "source": "consommation",
            "periode_facturation": periode,
            "consommation": {
                "debut": debut.isoformat(),
                "fin": fin.isoformat(),
                "taux_usd_eur_micros": reglages.taux_usd_eur_micros,
                "marge_bp": reglages.marge_bp,
                "cout_usd_micros": calcul["cout_usd_micros"],
                "appels": calcul["appels"],
                "lignes_sans_cout": calcul["lignes_sans_cout"],
                "reservations_ouvertes": reservations_ouvertes,
            },
        }
        try:
            brouillon = self.service_factures.create_brouillon(donnees, current_user, champs_supplementaires)
        except DuplicateKeyError:
            compte_rendu["deja_factures"].append({"organism_id": organism_id, "nom": nom, "facture_id": None, "statut": None})
            return
        except AppException as erreur:
            logger.warning(f"[FACTURATION] Brouillon non créé pour l'organisme {organism_id} : {erreur.message}")
            compte_rendu["ignores"].append({"organism_id": organism_id, "nom": nom, "raison": erreur.message})
            return

        compte_rendu["crees"].append(
            {
                "organism_id": organism_id,
                "nom": nom,
                "facture_id": str(brouillon.get("_id") or brouillon.get("id")),
                "total_ht_cents": brouillon.get("total_ht_cents"),
                "total_ttc_cents": brouillon.get("total_ttc_cents"),
                "nombre_lignes": len(lignes_saisies),
                "appels": calcul["appels"],
                "lignes_sans_cout": calcul["lignes_sans_cout"],
                "reservations_ouvertes": reservations_ouvertes,
            }
        )

    # ------------------------------------------------------------------
    # Calcul des lignes (fonctions pures)
    # ------------------------------------------------------------------

    @staticmethod
    def calculer_lignes(lignes_registre: list, taux_usd_eur_micros: int, marge_bp: int) -> dict:
        """Transforme les groupes (type, modèle) du registre en lignes de facture, triées par montant décroissant.

        Les groupes dont le montant arrondi vaut 0 centime ne donnent aucune ligne. Si le nombre de lignes dépasse
        la limite d'une facture, les plus petits montants sont regroupés dans une dernière ligne « Autres modèles ».
        """
        candidates = []
        cout_total = 0
        appels_total = 0
        sans_cout_total = 0
        for groupe in lignes_registre:
            cout_total += groupe["cost_usd_micros"]
            appels_total += groupe["appels"]
            sans_cout_total += groupe["lignes_sans_cout"]
            prix_micros = prix_en_micro_euros(groupe["cost_usd_micros"], taux_usd_eur_micros, marge_bp)
            centimes = micro_euros_vers_centimes(prix_micros)
            if centimes <= 0:
                continue
            candidates.append(
                {
                    "description": FacturationConsommationService._description(groupe),
                    "montant_cents": centimes,
                    "prix_micros": prix_micros,
                    "appels": groupe["appels"],
                }
            )
        candidates.sort(key=lambda element: (-element["montant_cents"], element["description"]))

        if len(candidates) > MAX_LIGNES:
            gardees = candidates[: MAX_LIGNES - 1]
            regroupees = candidates[MAX_LIGNES - 1 :]
            prix_micros = 0
            appels = 0
            for element in regroupees:
                prix_micros += element["prix_micros"]
                appels += element["appels"]
            gardees.append(
                {
                    "description": f"Autres modèles ({len(regroupees)}) : {appels} appel(s)",
                    "montant_cents": micro_euros_vers_centimes(prix_micros),
                    "prix_micros": prix_micros,
                    "appels": appels,
                }
            )
            candidates = gardees

        return {
            "lignes_facture": candidates,
            "cout_usd_micros": cout_total,
            "appels": appels_total,
            "lignes_sans_cout": sans_cout_total,
        }

    @staticmethod
    def _description(groupe: dict) -> str:
        libelle = LIBELLES_TYPE.get(groupe["type"], groupe["type"])
        texte = f"{libelle} {groupe['modelused']} : {groupe['appels']} appel(s)"
        tokens = groupe["tokens_in"] + groupe["tokens_out"]
        if tokens > 0:
            texte = f"{texte}, {tokens} tokens"
        return texte[:LONGUEUR_MAX_DESCRIPTION]
