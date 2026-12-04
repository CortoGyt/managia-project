import hashlib
from datetime import datetime, timezone

from app.core.exceptions import (
    AppException,
    AuthorizationException,
    ValidationException,
)
from app.core.logger import get_logger
from app.crud.counter_crud import CounterCRUD
from app.crud.facture_crud import FactureCRUD
from app.crud.facture_pdf_crud import FacturePdfCRUD
from app.crud.organismes_crud import OrganismeCRUD
from app.models.facture_model import (
    INDEMNITE_RECOUVREMENT_DEFAUT_CENTS,
    CategorieOperation,
    FactureCreate,
    FactureUpdate,
    LigneFactureCreate,
    StatutFacture,
    TypeDocument,
)
from app.models.users_model import UserDisplay
from app.services.base import ServiceBase
from app.utils.facture.emission_facture import (
    construire_snapshot,
    verifier_pret_pour_emission,
)
from app.utils.facture.facture_calculs import calculer_facture, formater_euros
from app.utils.facture.facture_html import GABARIT_VERSION, construire_html_facture
from app.utils.facture.numerotation import cle_compteur, formater_numero
from app.utils.timezone_utils import heure_actuelle_paris
from fastapi import status
from pymongo.errors import ConfigurationError, OperationFailure, PyMongoError
from pymongo.write_concern import WriteConcern

try:
    from app.utils.facture.facture_pdf import generer_pdf
except (ImportError, OSError):
    # Bibliothèques système de WeasyPrint absentes : l'application démarre quand même, seules la
    # génération et le téléchargement des PDF sont indisponibles (503), pas l'émission.
    generer_pdf = None

logger = get_logger(__name__)

# Champs de FactureUpdate recopiés tels quels (hors dates, client et lignes, traités à part)
CHAMPS_SIMPLES_MODIFIABLES = (
    "categorie_operation",
    "adresse_livraison",
    "conditions_paiement",
    "taux_penalites_retard_bp",
    "indemnite_recouvrement_cents",
    "mention_tva",
    "tva_sur_les_debits",
)
CHAMPS_DATES_MODIFIABLES = ("date_prestation", "date_echeance")

# Code d'erreur MongoDB : les transactions ne sont pas supportées (serveur hors replica set)
CODE_ERREUR_TRANSACTIONS_NON_SUPPORTEES = 20


class FactureService(ServiceBase):
    """Gestion des brouillons de facture.

    Périmètre : le SuperAdmin voit tout et fait toutes les écritures. Un Admin est destinataire :
    il ne voit que les documents émis dont son organisme est le client, jamais les brouillons.
    Les rôles autorisés à écrire sont contrôlés sur les routes (ROLES_ECRITURE_FACTURATION).
    Un document hors périmètre est traité comme introuvable (404) : on ne révèle pas
    son existence.

    Tous les montants sont calculés ici, côté serveur, en centimes entiers.
    """

    def __init__(
        self,
        crud: FactureCRUD | None = None,
        organisme_crud: OrganismeCRUD | None = None,
        counter_crud: CounterCRUD | None = None,
        pdf_crud: FacturePdfCRUD | None = None,
    ):
        super().__init__()
        self.crud = crud if crud is not None else FactureCRUD()
        self.organisme_crud = organisme_crud if organisme_crud is not None else OrganismeCRUD()
        self.counter_crud = counter_crud if counter_crud is not None else CounterCRUD()
        self.pdf_crud = pdf_crud if pdf_crud is not None else FacturePdfCRUD()

    # ------------------------------------------------------------------
    # Périmètre et chargements
    # ------------------------------------------------------------------

    def _organisme_du_perimetre(self, current_user: UserDisplay) -> str | None:
        """None pour le SuperAdmin (aucune restriction), sinon l'organisme de l'utilisateur."""
        roles = current_user.roles or []
        if "SuperAdmin" in roles:
            return None
        organism_id = str(current_user.organism_id) if current_user.organism_id else None
        if not organism_id:
            raise AuthorizationException("Votre compte n'est rattaché à aucun organisme")
        return organism_id

    def _charger_facture(self, facture_id: str, current_user: UserDisplay, session=None) -> dict:
        """Charge une facture dans le périmètre de l'utilisateur, sinon 404.

        Avec une session, la lecture se fait dans la transaction en cours.
        """
        facture_oid = self._analyser_id(facture_id, "facture_id")
        perimetre = self._organisme_du_perimetre(current_user)
        facture = self.crud.obtenir_facture(facture_oid, session=session)
        if facture is None:
            raise AppException("Facture introuvable", status.HTTP_404_NOT_FOUND)
        if perimetre is not None and (
            facture.get("client_id") != perimetre or facture.get("statut") == StatutFacture.BROUILLON.value
        ):
            raise AppException("Facture introuvable", status.HTTP_404_NOT_FOUND)
        return facture

    def _charger_organisme(self, organisme_id: str, champ: str, libelle: str) -> dict:
        """Charge un organisme par son id, sinon erreur de validation."""
        self._analyser_id(organisme_id, champ)
        organisme = self.organisme_crud.obtenir_organisme(organisme_id)
        if organisme is None:
            raise ValidationException(f"{libelle} introuvable")
        return organisme

    def _determiner_emetteur(self, data: FactureCreate) -> str:
        """Organisme émetteur : toujours précisé par le SuperAdmin qui crée le brouillon."""
        if not data.emetteur_id:
            raise ValidationException("L'organisme émetteur (emetteur_id) est obligatoire")
        return data.emetteur_id

    def _charger_facture_origine(self, facture_id: str, current_user: UserDisplay) -> dict:
        """Charge la facture d'origine d'un avoir : doit être une facture (pas déjà un avoir),
        émise ou payée. Un avoir sur un brouillon ou sur une facture annulée n'a pas de sens.
        """
        origine = self._charger_facture(facture_id, current_user)
        if origine.get("type") != TypeDocument.FACTURE.value:
            raise AppException("Un avoir ne peut être créé que sur une facture", status.HTTP_409_CONFLICT)
        statuts_autorises = (StatutFacture.EMISE.value, StatutFacture.PAYEE.value)
        if origine.get("statut") not in statuts_autorises:
            raise AppException(
                "Un avoir ne peut être créé que sur une facture émise ou payée",
                status.HTTP_409_CONFLICT,
            )
        return origine

    def _exiger_brouillon(self, facture: dict, action: str) -> None:
        if facture.get("statut") != StatutFacture.BROUILLON.value:
            raise AppException(
                f"Seul un brouillon peut être {action}",
                status.HTTP_409_CONFLICT,
            )

    # ------------------------------------------------------------------
    # Outils de construction
    # ------------------------------------------------------------------

    @staticmethod
    def _date_en_texte(valeur) -> str | None:
        """Les dates calendaires sont stockées en chaîne ISO AAAA-MM-JJ."""
        if valeur is None:
            return None
        return valeur.isoformat()

    @staticmethod
    def _calculer(lignes_saisies: list) -> dict:
        """Calcule lignes et totaux à partir des lignes saisies (entiers en centimes)."""
        lignes = []
        for ligne in lignes_saisies:
            lignes.append({
                "description": ligne.description,
                "quantite_centiemes": ligne.quantite_centiemes,
                "prix_unitaire_ht_cents": ligne.prix_unitaire_ht_cents,
                "taux_tva_bp": ligne.taux_tva_bp,
            })
        return calculer_facture(lignes)

    @staticmethod
    def _valeur_ou_defaut(valeur, defaut):
        if valeur is not None:
            return valeur
        return defaut

    # ------------------------------------------------------------------
    # Opérations
    # ------------------------------------------------------------------

    def creer_brouillon(
        self, data: FactureCreate, current_user: UserDisplay, champs_supplementaires: dict | None = None
    ) -> dict:
        """Crée un brouillon : pas de numéro, pas de snapshot, totaux calculés.

        champs_supplementaires : champs ajoutés tels quels au document, pour les brouillons générés par le
        système (par exemple la facturation mensuelle de la consommation). Jamais fournis par l'API.
        """
        emetteur_id = self._determiner_emetteur(data)
        emetteur = self._charger_organisme(emetteur_id, "emetteur_id", "Organisme émetteur")
        client = self._charger_organisme(data.client_id, "client_id", "Client")

        if str(client["_id"]) == str(emetteur["_id"]):
            raise ValidationException("L'émetteur et le client ne peuvent pas être identiques")

        calcul = self._calculer(data.lignes)

        categorie = self._valeur_ou_defaut(data.categorie_operation, CategorieOperation.PRESTATION_SERVICES)
        document = {
            "type": TypeDocument.FACTURE.value,
            "statut": StatutFacture.BROUILLON.value,
            "numero": None,
            "facture_origine_id": None,
            "emetteur_id": str(emetteur["_id"]),
            "client_id": str(client["_id"]),
            "lignes": calcul["lignes"],
            "total_ht_cents": calcul["total_ht_cents"],
            "detail_tva": calcul["detail_tva"],
            "total_tva_cents": calcul["total_tva_cents"],
            "total_ttc_cents": calcul["total_ttc_cents"],
            "date_emission": None,
            "date_prestation": self._date_en_texte(data.date_prestation),
            "date_echeance": self._date_en_texte(data.date_echeance),
            "categorie_operation": categorie.value,
            "adresse_livraison": data.adresse_livraison,
            "conditions_paiement": self._valeur_ou_defaut(
                data.conditions_paiement, emetteur.get("conditions_paiement_defaut")
            ),
            "taux_penalites_retard_bp": self._valeur_ou_defaut(
                data.taux_penalites_retard_bp, emetteur.get("taux_penalites_retard_bp_defaut")
            ),
            "indemnite_recouvrement_cents": self._valeur_ou_defaut(
                data.indemnite_recouvrement_cents, INDEMNITE_RECOUVREMENT_DEFAUT_CENTS
            ),
            "mention_tva": data.mention_tva,
            "tva_sur_les_debits": self._valeur_ou_defaut(data.tva_sur_les_debits, False),
            "created_at": datetime.now(timezone.utc),
            "created_by": current_user.email,
            "emise_at": None,
            "payee_at": None,
        }

        if champs_supplementaires:
            document.update(champs_supplementaires)

        cree = self.crud.creer_brouillon(document)
        return self._serialiser_document(cree)

    def creer_avoir(self, facture_id: str, current_user: UserDisplay) -> dict:
        """Crée un brouillon d'avoir à partir d'une facture émise ou payée.

        Les lignes sont copiées de la facture d'origine (avoir total par défaut) : l'avoir
        reste ensuite un brouillon ordinaire, modifiable via PATCH et supprimable comme
        n'importe quel autre, ce qui permet un avoir partiel en éditant ou en retirant des
        lignes avant son émission.
        """
        origine = self._charger_facture_origine(facture_id, current_user)

        lignes_saisies = []
        for ligne in origine.get("lignes") or []:
            lignes_saisies.append(LigneFactureCreate(
                description=ligne["description"],
                quantite_centiemes=ligne["quantite_centiemes"],
                prix_unitaire_ht_cents=ligne["prix_unitaire_ht_cents"],
                taux_tva_bp=ligne["taux_tva_bp"],
            ))
        calcul = self._calculer(lignes_saisies)

        document = {
            "type": TypeDocument.AVOIR.value,
            "statut": StatutFacture.BROUILLON.value,
            "numero": None,
            "facture_origine_id": str(origine["_id"]),
            "emetteur_id": origine.get("emetteur_id"),
            "client_id": origine.get("client_id"),
            "lignes": calcul["lignes"],
            "total_ht_cents": calcul["total_ht_cents"],
            "detail_tva": calcul["detail_tva"],
            "total_tva_cents": calcul["total_tva_cents"],
            "total_ttc_cents": calcul["total_ttc_cents"],
            "date_emission": None,
            "date_prestation": origine.get("date_prestation"),
            "date_echeance": None,
            "categorie_operation": origine.get("categorie_operation"),
            "adresse_livraison": origine.get("adresse_livraison"),
            "conditions_paiement": None,
            "taux_penalites_retard_bp": None,
            "indemnite_recouvrement_cents": None,
            "mention_tva": origine.get("mention_tva"),
            "tva_sur_les_debits": origine.get("tva_sur_les_debits", False),
            "created_at": datetime.now(timezone.utc),
            "created_by": current_user.email,
            "emise_at": None,
            "payee_at": None,
        }

        cree = self.crud.creer_brouillon(document)
        return self._serialiser_document(cree)

    def obtenir_facture(self, facture_id: str, current_user: UserDisplay) -> dict:
        facture = self._charger_facture(facture_id, current_user)
        return self._serialiser_document(facture)

    def lister_factures(
        self,
        current_user: UserDisplay,
        statut: StatutFacture | None = None,
        emetteur_id: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list:
        """Liste les documents du périmètre, les plus récents d'abord.

        Un Admin ne reçoit que les documents émis dont son organisme est le client.
        emetteur_id n'a d'effet que pour le SuperAdmin ; il est ignoré pour un Admin.
        """
        requete = {}
        perimetre = self._organisme_du_perimetre(current_user)
        if perimetre is not None:
            if statut == StatutFacture.BROUILLON:
                return []
            requete["client_id"] = perimetre
            requete["statut"] = {"$ne": StatutFacture.BROUILLON.value}
        elif emetteur_id:
            requete["emetteur_id"] = emetteur_id.lower()
        if statut is not None:
            requete["statut"] = statut.value

        factures = self.crud.lister_factures(requete, skip=skip, limit=limit)
        resultat = []
        for facture in factures:
            resultat.append(self._serialiser_document(facture))
        return resultat

    def mettre_a_jour_brouillon(self, facture_id: str, data: FactureUpdate, current_user: UserDisplay) -> dict:
        """Modifie un brouillon. Si les lignes sont fournies, elles remplacent toutes les lignes
        et les totaux sont recalculés."""
        facture = self._charger_facture(facture_id, current_user)
        self._exiger_brouillon(facture, "modifié")

        recus = data.model_fields_set
        champs = {}

        if "client_id" in recus:
            if data.client_id is None:
                raise ValidationException("Le client ne peut pas être vide")
            client = self._charger_organisme(data.client_id, "client_id", "Client")
            if str(client["_id"]) == str(facture.get("emetteur_id")):
                raise ValidationException("L'émetteur et le client ne peuvent pas être identiques")
            champs["client_id"] = str(client["_id"])

        if "lignes" in recus:
            if data.lignes is None:
                raise ValidationException("Les lignes ne peuvent pas être vides")
            calcul = self._calculer(data.lignes)
            champs["lignes"] = calcul["lignes"]
            champs["total_ht_cents"] = calcul["total_ht_cents"]
            champs["detail_tva"] = calcul["detail_tva"]
            champs["total_tva_cents"] = calcul["total_tva_cents"]
            champs["total_ttc_cents"] = calcul["total_ttc_cents"]

        for nom in CHAMPS_DATES_MODIFIABLES:
            if nom in recus:
                champs[nom] = self._date_en_texte(getattr(data, nom))

        for nom in CHAMPS_SIMPLES_MODIFIABLES:
            if nom in recus:
                valeur = getattr(data, nom)
                if isinstance(valeur, CategorieOperation):
                    valeur = valeur.value
                champs[nom] = valeur

        champs["updated_at"] = datetime.now(timezone.utc)

        facture_oid = self._analyser_id(facture_id, "facture_id")
        if not self.crud.mettre_a_jour_brouillon(facture_oid, champs):
            raise AppException(
                "Cette facture n'est plus un brouillon et ne peut plus être modifiée",
                status.HTTP_409_CONFLICT,
            )

        return self._serialiser_document(self.crud.obtenir_facture(facture_oid))

    # ------------------------------------------------------------------
    # Émission
    # ------------------------------------------------------------------

    @staticmethod
    def _lever_si_problemes(problemes: dict) -> None:
        """Regroupe tous les problèmes détectés en une seule erreur de validation (400)."""
        messages = list(problemes["organismes"]) + list(problemes["facture"])
        if not messages:
            return
        texte = "Émission impossible : " + " ; ".join(messages) + "."
        if problemes["organismes"]:
            texte += " Les informations d'un organisme se complètent auprès d'un SuperAdmin."
        raise ValidationException(texte)

    def emettre(self, facture_id: str, current_user: UserDisplay) -> dict:
        """Émet un brouillon (facture ou avoir) : numéro, snapshots figés, statut émise, en
        UNE transaction.

        Si une étape échoue, rien n'est enregistré et aucun numéro n'est consommé. Il n'y a
        PAS de repli sans transaction : sans replica set, l'émission échoue (503).

        Tout est relu à l'intérieur de la transaction : si le brouillon est modifié ou émis
        par ailleurs en même temps, MongoDB détecte le conflit d'écriture et rejoue la
        transaction avec les données à jour (la facture déjà émise est alors refusée en 409).
        """
        facture_oid = self._analyser_id(facture_id, "facture_id")

        # Lu une première fois hors transaction, seulement pour savoir quel compteur préparer
        # (facture ou avoir) ; la facture elle-même est relue DANS la transaction ci-dessous.
        type_document = self._charger_facture(facture_id, current_user).get("type")

        def operation(session):
            facture = self._charger_facture(facture_id, current_user, session=session)
            self._exiger_brouillon(facture, "émis")

            emetteur = self._charger_organisme(facture.get("emetteur_id"), "emetteur_id", "Organisme émetteur")
            client = self._charger_organisme(facture.get("client_id"), "client_id", "Client")

            # La date est prise DANS la transaction, juste avant le numéro : si la transaction
            # est rejouée après un conflit, la date est recalculée.
            date_emission = heure_actuelle_paris().date()
            self._lever_si_problemes(
                verifier_pret_pour_emission(facture, emetteur, client, date_emission, type_document)
            )
            if type_document == TypeDocument.AVOIR.value:
                self._verifier_plafond_avoir(facture, session)

            annee = date_emission.year
            sequence = self.counter_crud.obtenir_valeur_suivante(cle_compteur(type_document, annee), session=session)
            numero = formater_numero(type_document, annee, sequence)

            emise_at = datetime.now(timezone.utc)
            champs = {
                "statut": StatutFacture.EMISE.value,
                "numero": numero,
                "date_emission": date_emission.isoformat(),
                "emetteur": construire_snapshot(emetteur, est_emetteur=True),
                "client": construire_snapshot(client, est_emetteur=False),
                "emise_at": emise_at,
                "emise_par": current_user.email,
                "updated_at": emise_at,
            }
            if not self.crud.emettre_brouillon(facture_oid, champs, session=session):
                raise AppException(
                    "Cette facture n'est plus un brouillon et ne peut pas être émise",
                    status.HTTP_409_CONFLICT,
                )
            return numero

        self._preparer_les_compteurs(type_document)

        try:
            with self.client.start_session() as session:
                session.with_transaction(
                    operation, write_concern=WriteConcern("majority")
                )
        except ConfigurationError as erreur:
            raise self._transactions_indisponibles(erreur) from erreur
        except OperationFailure as erreur:
            if erreur.code == CODE_ERREUR_TRANSACTIONS_NON_SUPPORTEES:
                raise self._transactions_indisponibles(erreur) from erreur
            raise

        self._archiver_apres_emission(facture_oid)
        return self._serialiser_document(self.crud.obtenir_facture(facture_oid))

    def _verifier_plafond_avoir(self, avoir: dict, session) -> None:
        """Refuse (400) un avoir qui ferait dépasser, avec les avoirs déjà émis, le montant HT de la facture
        d'origine. Comparaison en HT : la TVA, arrondie document par document, ferait dépasser le TTC
        d'un centime avec des avoirs partiels qui annulent pourtant exactement la facture.
        Lu dans la transaction d'émission."""
        origine_id = avoir.get("facture_origine_id")
        origine = self.crud.obtenir_facture(self._analyser_id(origine_id, "facture_origine_id"), session=session)
        if not origine:
            raise ValidationException("Émission impossible : la facture d'origine de cet avoir est introuvable.")

        deja_ht, _deja_ttc = self.crud.totaux_avoirs_emis(origine_id, session=session)
        total_origine_ht = origine.get("total_ht_cents", 0)
        if deja_ht + avoir.get("total_ht_cents", 0) > total_origine_ht:
            reste_ht = max(total_origine_ht - deja_ht, 0)
            raise ValidationException(
                f"Émission impossible : avec cet avoir ({formater_euros(avoir.get('total_ht_cents', 0))} HT), "
                f"le total des avoirs dépasserait le montant de la facture {origine.get('numero')} "
                f"({formater_euros(total_origine_ht)} HT). "
                f"Reste à créditer : {formater_euros(reste_ht)} HT."
            )

    def marquer_payee(self, facture_id: str, current_user: UserDisplay) -> dict:
        """Marque une facture émise comme payée. Un avoir ne peut pas être marqué payé (ce
        n'est pas une dette à régler) ; le marquage est définitif, sans transition retour.
        """
        facture = self._charger_facture(facture_id, current_user)
        if facture.get("type") != TypeDocument.FACTURE.value:
            raise AppException("Un avoir ne peut pas être marqué payé", status.HTTP_409_CONFLICT)
        if facture.get("statut") != StatutFacture.EMISE.value:
            raise AppException(
                "Seule une facture émise peut être marquée payée",
                status.HTTP_409_CONFLICT,
            )

        facture_oid = self._analyser_id(facture_id, "facture_id")
        payee_at = datetime.now(timezone.utc)
        champs = {
            "statut": StatutFacture.PAYEE.value,
            "payee_at": payee_at,
            "payee_par": current_user.email,
            "updated_at": payee_at,
        }
        if not self.crud.marquer_payee(facture_oid, champs):
            raise AppException(
                "Cette facture n'est plus émise et ne peut pas être marquée payée",
                status.HTTP_409_CONFLICT,
            )

        return self._serialiser_document(self.crud.obtenir_facture(facture_oid))

    def _preparer_les_compteurs(self, type_document: str) -> None:
        """Crée, hors transaction, les compteurs de l'année en cours et de la suivante,
        pour le type de document concerné (facture ou avoir).

        Obligatoire AVANT la transaction : un compteur créé pendant qu'elle est ouverte serait
        invisible dans son instantané, et la toute première émission de l'année échouerait.
        L'année suivante couvre le passage de minuit le 31 décembre.
        """
        annee = heure_actuelle_paris().year
        for annee_a_preparer in (annee, annee + 1):
            self.counter_crud.assurer_existence(cle_compteur(type_document, annee_a_preparer))

    @staticmethod
    def _transactions_indisponibles(erreur: Exception) -> AppException:
        return AppException(
            "L'émission d'une facture nécessite une base de données avec transactions : service indisponible",
            status.HTTP_503_SERVICE_UNAVAILABLE,
            log_details=f"Transactions MongoDB indisponibles : {erreur}",
        )

    # ------------------------------------------------------------------
    # PDF
    # ------------------------------------------------------------------

    @staticmethod
    def _nom_de_fichier(prefixe: str, valeur) -> str:
        """Nom de fichier sûr : seuls les lettres, chiffres, tirets et soulignés sont conservés."""
        brut = f"{prefixe}-{valeur}"
        nettoye = ""
        for caractere in brut:
            if caractere.isascii() and (caractere.isalnum() or caractere in "-_"):
                nettoye += caractere
            else:
                nettoye += "_"
        return nettoye + ".pdf"

    @staticmethod
    def _produire_pdf(facture: dict, emetteur: dict, client: dict) -> bytes:
        if generer_pdf is None:
            raise AppException(
                "La génération de PDF est indisponible sur ce serveur",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return generer_pdf(construire_html_facture(facture, emetteur, client))

    def _lire_pdf_archive(self, facture: dict) -> bytes:
        """Lit le PDF archivé et vérifie son empreinte : un fichier altéré n'est JAMAIS servi."""
        octets = self.pdf_crud.read(facture["pdf_file_id"])
        if octets is None:
            logger.error(f"PDF archivé introuvable pour la facture {facture.get('_id')}")
            raise AppException(
                "Le PDF archivé de cette facture est introuvable",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        if hashlib.sha256(octets).hexdigest() != facture.get("pdf_sha256"):
            logger.error(f"Empreinte du PDF archivé incorrecte pour la facture {facture.get('_id')}")
            raise AppException(
                "Le PDF archivé de cette facture est altéré",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return octets

    def _archiver_pdf(self, facture_oid, facture: dict) -> bytes:
        """Génère le PDF d'une facture émise (à partir de ses snapshots) et l'archive.

        Renvoie les octets à servir. Si un autre appel a archivé son PDF en premier, le nôtre est
        supprimé et on sert celui de l'archive : une facture n'a jamais qu'un seul PDF.
        """
        octets = self._produire_pdf(facture, facture["emetteur"], facture["client"])
        empreinte = hashlib.sha256(octets).hexdigest()
        nom = self._nom_de_fichier(facture.get("type") or "facture", facture.get("numero"))

        file_id = self.pdf_crud.store(octets, nom, {
            "facture_id": str(facture_oid),
            "numero": facture.get("numero"),
            "sha256": empreinte,
            "gabarit_version": GABARIT_VERSION,
        })
        champs = {
            "pdf_file_id": file_id,
            "pdf_sha256": empreinte,
            "pdf_taille": len(octets),
            "pdf_gabarit_version": GABARIT_VERSION,
            "pdf_genere_at": datetime.now(timezone.utc),
        }
        try:
            rattache = self.crud.attacher_pdf(facture_oid, champs)
        except PyMongoError:
            self.pdf_crud.delete(file_id)
            raise

        if rattache:
            return octets

        self.pdf_crud.delete(file_id)
        return self._lire_pdf_archive(self.crud.obtenir_facture(facture_oid))

    def _archiver_apres_emission(self, facture_oid) -> None:
        """Archive le PDF juste après l'émission.

        La facture est DÉJÀ émise (transaction validée, numéro consommé) : un échec ici ne doit
        jamais faire croire que l'émission a échoué. Le PDF sera alors généré au premier
        téléchargement. D'où le except large, volontaire : on journalise toute l'erreur.
        """
        try:
            facture = self.crud.obtenir_facture(facture_oid)
            self._archiver_pdf(facture_oid, facture)
        except Exception:
            logger.exception(
                f"PDF de la facture {facture_oid} non archivé à l'émission, "
                "il sera généré au premier téléchargement"
            )

    def obtenir_pdf(self, facture_id: str, current_user: UserDisplay) -> tuple:
        """Renvoie (octets du PDF, nom du fichier).

        - Facture émise : le PDF archivé, généré une seule fois (à l'émission, ou ici au premier
          téléchargement si la génération avait échoué).
        - Brouillon : un PDF filigrané « BROUILLON » généré à la volée, jamais archivé.
        """
        facture = self._charger_facture(facture_id, current_user)
        facture_oid = facture["_id"]

        if facture.get("statut") == StatutFacture.BROUILLON.value:
            emetteur = self._charger_organisme(facture.get("emetteur_id"), "emetteur_id", "Organisme émetteur")
            client = self._charger_organisme(facture.get("client_id"), "client_id", "Client")
            octets = self._produire_pdf(facture, emetteur, client)
            return octets, self._nom_de_fichier("brouillon", facture_oid)

        nom = self._nom_de_fichier(facture.get("type") or "facture", facture.get("numero"))
        if facture.get("pdf_file_id") is not None:
            return self._lire_pdf_archive(facture), nom
        return self._archiver_pdf(facture_oid, facture), nom

    def supprimer_brouillon(self, facture_id: str, current_user: UserDisplay) -> None:
        facture = self._charger_facture(facture_id, current_user)
        self._exiger_brouillon(facture, "supprimé")

        facture_oid = self._analyser_id(facture_id, "facture_id")
        if not self.crud.supprimer_brouillon(facture_oid):
            raise AppException(
                "Cette facture n'est plus un brouillon et ne peut plus être supprimée",
                status.HTTP_409_CONFLICT,
            )
