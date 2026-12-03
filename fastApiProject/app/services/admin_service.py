"""
Couche service admin pour les opérations de configuration système.

Coordonne :
- La gestion de la configuration des modèles
- La logique de validation
- La gestion des erreurs et la journalisation
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.config import settings
from app.core.exceptions import ValidationException
from app.core.logger import get_logger
from app.services.base import ServiceBase
from app.services.models_config_service import ModelsConfigService

logger = get_logger(__name__)

# La sauvegarde tourne chaque nuit à 2 h (UTC) : 26 h laissent deux heures de marge.
SEUIL_ALERTE_SAUVEGARDE = timedelta(hours=26)
# Le script de sauvegarde garde 90 jours d'historique : une ligne par nuit.
LIGNES_HISTORIQUE_SAUVEGARDE = 90


class AdminService(ServiceBase):
    """Service pour les opérations admin, avec validation et coordination."""

    def __init__(self):
        super().__init__()
        """Initialise avec la dépendance vers le service de configuration des modèles."""
        self.models_config_service = ModelsConfigService()

    def obtenir_config_modeles(self) -> list[dict[str, Any]]:
        """
        Récupère la configuration de tous les modèles.

        Returns:
            List[Dict]: Liste de tous les modèles (actifs et inactifs)

        Raises:
            AppException: Si l'opération du service échoue
        """
        logger.info("Récupération de la configuration de tous les modèles")
        models = self.models_config_service.obtenir_tous_les_modeles()
        logger.debug(f"{len(models)} modèle(s) récupéré(s) depuis la configuration")
        return models

    def basculer_modele(
        self,
        model_id: str,
        is_active: bool,
        user_email: str | None = None,
        disabled_reason: str | None = None
    ) -> dict[str, Any]:
        """
        Bascule l'état actif/inactif d'un modèle.

        Valide les entrées, vérifie l'usage en session en cas de désactivation, appelle le service, journalise l'action.

        Args:
            model_id: Identifiant du modèle
            is_active: État actif souhaité
            user_email: Email de l'utilisateur effectuant l'action (pour l'audit)
            disabled_reason: Requis si is_active vaut False ; motif de la désactivation

        Returns:
            Dict: Configuration du modèle mise à jour

        Raises:
            ValidationException: Si model_id, is_active ou disabled_reason est invalide
            AppException: Si l'opération de bascule échoue
        """
        # Valide les entrées
        if not model_id:
            raise ValidationException(
                message="L'ID du modèle est obligatoire",
                log_details=f"model_id vide fourni par {user_email}"
            )

        if is_active is None:
            raise ValidationException(
                message="L'état actif (is_active) est obligatoire",
                log_details=f"is_active manquant pour le modèle {model_id} par {user_email}"
            )

        # En cas de désactivation, disabled_reason est requis
        if not is_active and not disabled_reason:
            raise ValidationException(
                message="Le motif de la désactivation est obligatoire (disabled_reason)",
                log_details=f"Tentative de désactivation du modèle {model_id} sans motif par {user_email}"
            )

        # Journal d'audit
        logger.info(
            f"L'utilisateur {user_email} bascule le modèle {model_id} vers active={is_active}"
        )

        # Effectue la bascule via le service
        result = self.models_config_service.basculer_modele(
            model_id=model_id,
            is_active=is_active,
            disabled_reason=disabled_reason,
            disabled_by=user_email
        )

        logger.info(f"Modèle basculé avec succès : {model_id} -> {is_active}")
        return result

    def obtenir_etat_sauvegarde(self, maintenant: datetime | None = None) -> dict[str, Any]:
        """Lit l'état écrit par mongo-backup.sh (etat_systeme_db, document « sauvegarde »).

        Hors production, la sauvegarde ne tourne pas : surveillee vaut False et il n'y a jamais d'alerte.
        En production, en_alerte vaut True si aucune réussite n'est enregistrée ou si la dernière
        date de plus de SEUIL_ALERTE_SAUVEGARDE.
        """
        maintenant = maintenant or datetime.now(timezone.utc)
        document = self.db["etat_systeme_db"].find_one({"_id": "sauvegarde"}) or {}

        derniere_reussite = self._en_utc(document.get("derniere_reussite"))
        dernier_echec = self._en_utc(document.get("dernier_echec"))
        surveillee = settings.APP_ENV == "prod"

        age_heures = None
        if derniere_reussite is not None:
            age_heures = round((maintenant - derniere_reussite).total_seconds() / 3600, 1)

        en_alerte = surveillee and (
            derniere_reussite is None or maintenant - derniere_reussite > SEUIL_ALERTE_SAUVEGARDE
        )
        if en_alerte:
            logger.warning(f"Sauvegarde MongoDB en retard : dernière réussite = {derniere_reussite}")

        return {
            "surveillee": surveillee,
            "en_alerte": en_alerte,
            "derniere_reussite": derniere_reussite.isoformat() if derniere_reussite else None,
            "age_heures": age_heures,
            "dernier_echec": dernier_echec.isoformat() if dernier_echec else None,
            "taille_octets": document.get("taille_octets"),
            "historique": self._historique_sauvegardes(),
        }

    def _historique_sauvegardes(self) -> list[dict[str, Any]]:
        """Lignes écrites par mongo-backup.sh, de la plus récente à la plus ancienne."""
        lignes = (
            self.db["historique_sauvegardes_db"]
            .find({}, {"_id": 0, "date": 1, "resultat": 1, "taille_octets": 1})
            .sort("date", -1)
            .limit(LIGNES_HISTORIQUE_SAUVEGARDE)
        )
        historique = []
        for ligne in lignes:
            date = self._en_utc(ligne.get("date"))
            historique.append({
                "date": date.isoformat() if date else None,
                "resultat": ligne.get("resultat"),
                "taille_octets": ligne.get("taille_octets"),
            })
        return historique

    @staticmethod
    def _en_utc(valeur: Any) -> datetime | None:
        """Date lue en base, ramenée en UTC (une date sans fuseau est considérée comme UTC)."""
        if not isinstance(valeur, datetime):
            return None
        if valeur.tzinfo is None:
            return valeur.replace(tzinfo=timezone.utc)
        return valeur.astimezone(timezone.utc)
