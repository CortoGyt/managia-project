from datetime import datetime

from app.crud.base_crud import BaseCRUD
from app.models.consommation_model import StatutConsommation, StatutCout
from pymongo.errors import DuplicateKeyError


class ConsommationCRUD(BaseCRUD):
    """Accès aux données du registre de consommation. Aucune règle métier ici : les plafonds, les
    conversions de devise et la facturation vivent dans les services.

    Les identifiants d'organisme sont stockés en chaînes. Les coûts sont des entiers en micro-dollars.
    """

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.consommation_collection

    def ajouter(self, document: dict) -> tuple[dict, bool]:
        """Écrit une ligne du registre de façon idempotente sur request_id.

        Renvoie (ligne, cree). Si une ligne avec le même request_id existe déjà, rien n'est écrit et
        la ligne existante est renvoyée avec cree = False.
        """
        try:
            return self._insert(document), True
        except DuplicateKeyError:
            existante = self.db.find_one({"request_id": document["request_id"]})
            return existante, False

    def get_par_request_id(self, request_id: str) -> dict | None:
        """Renvoie la ligne portant cette clé d'idempotence, ou None."""
        return self.db.find_one({"request_id": request_id})

    def totaux_organisme(self, organism_id: str, debut: datetime, fin: datetime) -> dict:
        """Totaux de l'organisme pour la période [debut, fin)."""
        return self._totaux({"organism_id": organism_id}, debut, fin)

    def totaux_utilisateur(self, user_email: str, debut: datetime, fin: datetime) -> dict:
        """Totaux de l'utilisateur pour la période [debut, fin)."""
        return self._totaux({"user_email": user_email}, debut, fin)

    def _totaux(self, filtre: dict, debut: datetime, fin: datetime) -> dict:
        """Calcule les totaux d'un périmètre (organisme ou utilisateur) pour la période [debut, fin).

        - finalise_micros : somme des lignes finalisées dont la date de finalisation est dans la période ;
        - reserve_micros : somme des réservations encore ouvertes créées avant la fin de la période, sans
          borne basse (une réservation ouverte engage de l'argent tant qu'elle n'est pas réglée) ;
        - lignes_sans_cout : nombre de lignes finalisées de la période dont le coût est manquant.
        """
        finalise = self._somme(
            {
                **filtre,
                "statut": StatutConsommation.FINALISEE.value,
                "finalisee_at": {"$gte": debut, "$lt": fin},
            },
            "$cost_usd_micros",
        )
        reserve = self._somme(
            {
                **filtre,
                "statut": StatutConsommation.RESERVEE.value,
                "created_at": {"$lt": fin},
            },
            "$reserved_usd_micros",
        )
        lignes_sans_cout = self.db.count_documents(
            {
                **filtre,
                "statut": StatutConsommation.FINALISEE.value,
                "cout_statut": StatutCout.MANQUANT.value,
                "finalisee_at": {"$gte": debut, "$lt": fin},
            }
        )
        return {
            "finalise_micros": finalise,
            "reserve_micros": reserve,
            "lignes_sans_cout": lignes_sans_cout,
        }

    def _somme(self, filtre: dict, champ: str) -> int:
        """Somme d'un champ entier sur les lignes qui correspondent au filtre (0 si aucune)."""
        resultat = list(
            self.db.aggregate(
                [
                    {"$match": filtre},
                    {"$group": {"_id": None, "total": {"$sum": {"$ifNull": [champ, 0]}}}},
                ]
            )
        )
        if not resultat:
            return 0
        return int(resultat[0]["total"])
