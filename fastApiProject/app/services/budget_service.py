from dataclasses import dataclass
from datetime import datetime, time, timezone

from app.core.logger import get_logger
from app.crud.consommation_crud import ConsommationCRUD
from app.models.reglages_model import ReglagesEffectifs
from app.services.base import ServiceBase
from app.services.reglages_service import ReglagesService
from app.utils.calendar_utils import get_current_calendar_month
from app.utils.monnaie_utils import (
    MICROS_PAR_UNITE,
    centimes_vers_micro_euros,
    prix_en_micro_euros,
)

logger = get_logger(__name__)

SEUIL_ALERTE_POURCENT = 95


@dataclass(frozen=True)
class EtatBudget:
    """Situation du mois en cours, en micro-euros (prix facturé : coût converti, marge comprise).

    Sans organisme (SuperAdmin), les champs de l'organisme valent None et seul le plafond utilisateur s'applique.
    """
    prix_utilisateur_micros: int
    plafond_utilisateur_micros: int
    prix_organisme_micros: int | None = None
    plafond_organisme_micros: int | None = None

    @property
    def organisme_depasse(self) -> bool:
        """Plafond dur : atteint ou dépassé, la requête est refusée pour tous les utilisateurs de l'organisme."""
        if self.plafond_organisme_micros is None:
            return False
        return self.prix_organisme_micros >= self.plafond_organisme_micros

    @property
    def en_alerte(self) -> bool:
        """Au moins un des deux plafonds est à 95 % ou plus. Le plafond utilisateur n'est jamais bloquant."""
        if _atteint_le_seuil(self.prix_utilisateur_micros, self.plafond_utilisateur_micros):
            return True
        if self.plafond_organisme_micros is None:
            return False
        return _atteint_le_seuil(self.prix_organisme_micros, self.plafond_organisme_micros)

    @property
    def restant_micros(self) -> int:
        """Le plus petit montant restant des deux plafonds, jamais négatif."""
        restants = [self.plafond_utilisateur_micros - self.prix_utilisateur_micros]
        if self.plafond_organisme_micros is not None:
            restants.append(self.plafond_organisme_micros - self.prix_organisme_micros)
        return max(0, min(restants))


def _atteint_le_seuil(prix_micros: int, plafond_micros: int) -> bool:
    return prix_micros * 100 >= plafond_micros * SEUIL_ALERTE_POURCENT


def micro_euros_vers_euros(micro_euros: int) -> float:
    return micro_euros / MICROS_PAR_UNITE


class BudgetService(ServiceBase):
    """Calcule la situation budgétaire du mois à partir du registre de consommation."""

    def __init__(self):
        super().__init__()
        self.consommation = ConsommationCRUD()
        self.reglages = ReglagesService()

    def evaluer(self, user_email: str, organism_id: str | None, maintenant: datetime | None = None) -> EtatBudget:
        """Situation du mois calendaire en cours (UTC) pour l'utilisateur et son organisme."""
        debut, fin = self._bornes_du_mois(maintenant)
        reglages = self.reglages.get_effectifs(organism_id)

        engage_utilisateur = self.consommation.engage_micros_utilisateur(user_email, debut, fin)
        etat = {
            "prix_utilisateur_micros": self._prix(engage_utilisateur, reglages),
            "plafond_utilisateur_micros": centimes_vers_micro_euros(reglages.plafond_utilisateur_centimes),
        }
        if organism_id:
            engage_organisme = self.consommation.engage_micros_organisme(str(organism_id), debut, fin)
            etat["prix_organisme_micros"] = self._prix(engage_organisme, reglages)
            etat["plafond_organisme_micros"] = centimes_vers_micro_euros(reglages.plafond_organisme_centimes)
        return EtatBudget(**etat)

    @staticmethod
    def _prix(cout_usd_micros: int, reglages: ReglagesEffectifs) -> int:
        return prix_en_micro_euros(cout_usd_micros, reglages.taux_usd_eur_micros, reglages.marge_bp)

    @staticmethod
    def _bornes_du_mois(maintenant: datetime | None) -> tuple[datetime, datetime]:
        reference = (maintenant or datetime.now(timezone.utc)).date()
        premier_du_mois, premier_du_mois_suivant = get_current_calendar_month(reference)
        return (
            datetime.combine(premier_du_mois, time.min, tzinfo=timezone.utc),
            datetime.combine(premier_du_mois_suivant, time.min, tzinfo=timezone.utc),
        )
