import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.logger import get_logger
from app.crud.consommation_crud import ConsommationCRUD
from app.models.consommation_model import (
    RESERVATION_VIDEO_DEFAUT_USD_MICROS,
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
    usd_vers_micros,
)
from app.services.base import ServiceBase

logger = get_logger(__name__)


class ConsommationService(ServiceBase):
    """Écriture dans le registre de consommation, une ligne par appel à un modèle facturé par le fournisseur.

    L'écriture ne doit JAMAIS faire échouer la requête de l'utilisateur : le fournisseur a déjà été payé quand
    on écrit. En cas d'échec, la ligne complète est journalisée en erreur critique pour être rejouée à la main.
    """

    def __init__(self):
        super().__init__()
        self.crud = ConsommationCRUD()

    def enregistrer_appel(
        self,
        *,
        organism_id: str | None,
        user_email: str,
        type_appel: TypeConsommation,
        modelused: str,
        resultat_fournisseur: dict[str, Any],
        tokens_in: int = 0,
        tokens_out: int = 0,
        comparison_id: str | None = None,
        request_id: str | None = None,
        ref_collection: str | None = None,
        ref_id: str | None = None,
    ) -> dict | None:
        """Écrit la ligne finalisée d'un appel texte, image ou comparaison.

        Le coût vient de la réponse du fournisseur : « cost » et « cost_found » (absent de la réponse = coût
        manquant, à contrôler). Une erreur du fournisseur sans coût n'écrit rien.

        Renvoie la ligne écrite, ou None si rien n'a été écrit (erreur du fournisseur sans coût, ou échec).
        """
        cout = resultat_fournisseur.get("cost")
        cout_trouve = resultat_fournisseur.get("cost_found", "cost" in resultat_fournisseur)

        if resultat_fournisseur.get("error") and not cout:
            return None

        maintenant = datetime.now(timezone.utc)
        identifiant = request_id or uuid.uuid4().hex
        document = {
            "organism_id": str(organism_id) if organism_id else None,
            "user_email": user_email,
            "type": type_appel,
            "modelused": modelused,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "statut": StatutConsommation.FINALISEE,
            "cout_statut": StatutCout.FOURNI if cout_trouve else StatutCout.MANQUANT,
            "cost_usd_micros": None,
            "reserved_usd_micros": None,
            "request_id": identifiant,
            "comparison_id": comparison_id,
            "ref_collection": ref_collection,
            "ref_id": ref_id,
            "created_at": maintenant,
            "finalisee_at": maintenant,
        }

        try:
            if cout_trouve:
                document["cost_usd_micros"] = usd_vers_micros(cout or 0.0)
            ligne = LigneConsommation(**document).model_dump()
            enregistree, _ = self.crud.ajouter(ligne)
            return enregistree
        except Exception as e:  # INTENTIONNEL : le registre ne doit jamais faire échouer la requête déjà payée  # noqa: BLE001
            logger.critical(
                f"[CONSOMMATION] Ligne non écrite, à rejouer à la main : {document} "
                f"({type(e).__name__} : {e})"
            )
            return None

    # ------------------------------------------------------------------
    # Vidéo : réservation à la soumission, puis règlement (finalisation ou libération)
    # ------------------------------------------------------------------

    @staticmethod
    def cle_video(public_id: str) -> str:
        """Clé d'idempotence de la ligne d'une vidéo : l'identifiant public donné par le fournisseur."""
        return f"video:{public_id}"

    def reservations_ouvertes_avant(self, limite: datetime) -> list[dict]:
        """Réservations de vidéos encore ouvertes et créées avant la limite (pour la tâche de rattrapage)."""
        return self.crud.reservations_ouvertes_avant(limite)

    def reserver_video(
        self,
        *,
        organism_id: str | None,
        user_email: str,
        modelused: str,
        public_id: str,
        cout_annonce_usd: float | None = None,
        tokens_in: int = 0,
        ref_collection: str | None = None,
        ref_id: str | None = None,
    ) -> dict | None:
        """Réserve le coût estimé d'une vidéo au moment de la soumission.

        La réservation compte tout de suite dans les plafonds. Estimation : le coût annoncé par le fournisseur
        à la soumission s'il est positif, sinon le montant par défaut. Ne lève jamais d'exception.
        """
        estimation = RESERVATION_VIDEO_DEFAUT_USD_MICROS
        if cout_annonce_usd and cout_annonce_usd > 0:
            estimation = usd_vers_micros(cout_annonce_usd)
        document = {
            "organism_id": str(organism_id) if organism_id else None,
            "user_email": user_email,
            "type": TypeConsommation.VIDEO,
            "modelused": modelused,
            "tokens_in": tokens_in,
            "tokens_out": 0,
            "statut": StatutConsommation.RESERVEE,
            "cout_statut": StatutCout.ESTIME,
            "cost_usd_micros": None,
            "reserved_usd_micros": estimation,
            "request_id": self.cle_video(public_id),
            "ref_collection": ref_collection,
            "ref_id": ref_id,
        }
        try:
            ligne = LigneConsommation(**document).model_dump()
            enregistree, _ = self.crud.ajouter(ligne)
            return enregistree
        except Exception as e:  # noqa: BLE001  # INTENTIONNEL : la vidéo est déjà soumise et payée chez le fournisseur
            logger.critical(
                f"[CONSOMMATION] Réservation vidéo non écrite, à rejouer à la main : {document} "
                f"({type(e).__name__} : {e})"
            )
            return None

    def finaliser_video(
        self,
        *,
        public_id: str,
        cout_reel_usd: float | None,
        organism_id: str | None = None,
        user_email: str | None = None,
        modelused: str | None = None,
        tokens_in: int = 0,
        ref_collection: str | None = None,
        ref_id: str | None = None,
    ) -> bool:
        """Règle la réservation d'une vidéo terminée avec son coût réel. Renvoie True si elle vient d'être réglée.

        Un coût absent ou nul est enregistré comme manquant (à contrôler), sans montant. Si la réservation n'a
        jamais été écrite (échec d'écriture à la soumission) et que le contexte est fourni, la ligne finalisée
        est écrite directement. Un second règlement est ignoré. Ne lève jamais d'exception.
        """
        cle = self.cle_video(public_id)
        cout_trouve = bool(cout_reel_usd and cout_reel_usd > 0)
        cout_micros = usd_vers_micros(cout_reel_usd) if cout_trouve else None
        statut_cout = StatutCout.FOURNI if cout_trouve else StatutCout.MANQUANT
        try:
            if self.crud.finaliser(cle, cout_micros, statut_cout):
                return True
            if self.crud.obtenir_par_request_id(cle) is not None:
                logger.info(f"[CONSOMMATION] Vidéo {public_id} déjà réglée, second règlement ignoré")
                return False
            if not (user_email and modelused):
                logger.critical(
                    f"[CONSOMMATION] Vidéo {public_id} terminée sans réservation ni contexte, coût réel "
                    f"{cout_reel_usd} USD à écrire à la main"
                )
                return False
            maintenant = datetime.now(timezone.utc)
            ligne = LigneConsommation(
                organism_id=str(organism_id) if organism_id else None,
                user_email=user_email,
                type=TypeConsommation.VIDEO,
                modelused=modelused,
                tokens_in=tokens_in,
                statut=StatutConsommation.FINALISEE,
                cout_statut=statut_cout,
                cost_usd_micros=cout_micros,
                request_id=cle,
                ref_collection=ref_collection,
                ref_id=ref_id,
                created_at=maintenant,
                finalisee_at=maintenant,
            ).model_dump()
            _, cree = self.crud.ajouter(ligne)
            return cree
        except Exception as e:  # noqa: BLE001  # INTENTIONNEL : ne jamais faire échouer la tâche de fond
            logger.critical(
                f"[CONSOMMATION] Règlement de la vidéo {public_id} non écrit, coût réel {cout_reel_usd} USD "
                f"({type(e).__name__} : {e})"
            )
            return False

    def liberer_video(self, *, public_id: str, cout_signale_usd: float | None = None) -> bool:
        """Libère la réservation d'une vidéo en échec : rien n'est facturé. Renvoie True si elle vient d'être libérée.

        Si le fournisseur signale quand même un coût positif sur l'échec, il est journalisé pour le rapprochement
        avec le débit réel : la règle reste de ne pas facturer l'échec. Ne lève jamais d'exception.
        """
        if cout_signale_usd and cout_signale_usd > 0:
            logger.warning(
                f"[CONSOMMATION] Vidéo {public_id} en échec mais le fournisseur signale {cout_signale_usd} USD : "
                f"réservation libérée, à vérifier au rapprochement avec le débit réel"
            )
        try:
            liberee = self.crud.liberer(self.cle_video(public_id))
        except Exception as e:  # noqa: BLE001  # INTENTIONNEL : ne jamais faire échouer la tâche de fond
            logger.critical(
                f"[CONSOMMATION] Libération de la vidéo {public_id} non écrite ({type(e).__name__} : {e})"
            )
            return False
        if not liberee:
            logger.info(f"[CONSOMMATION] Vidéo {public_id} : aucune réservation ouverte à libérer")
        return liberee
