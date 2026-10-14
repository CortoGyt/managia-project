import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.logger import get_logger
from app.crud.consommation_crud import ConsommationCRUD
from app.models.consommation_model import (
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
        except Exception as e:  # INTENTIONNEL : le registre ne doit jamais faire échouer la requête déjà payée
            logger.critical(
                f"[CONSOMMATION] Ligne non écrite, à rejouer à la main : {document} "
                f"({type(e).__name__} : {e})"
            )
            return None
