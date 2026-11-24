"""
Couche service pour les préférences de modèles des organismes.
Gère la logique métier de gestion des préférences.
"""

import json

from app.core.cache import cache
from app.core.config import charger_config_modeles
from app.core.logger import get_logger
from app.crud.preferences_crud import preferences_crud
from app.services.base import ServiceBase
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class PreferencesService(ServiceBase):
    """Service de gestion des préférences de modèles des organismes."""

    def __init__(self):
        super().__init__()
        self.crud = preferences_crud
        self.cache = cache

    async def obtenir_preferences_organisme(self, org_id: str) -> dict:
        """
        Récupère la préférence de modèles autorisés de l'organisme.

        Args:
            org_id: ID de l'organisme

        Returns:
            dict: {organism_id, allowed_models, created_at, updated_at}
                 Renvoie les valeurs par défaut si aucune préférence n'existe
        """
        try:
            pref = self.crud.obtenir_preference(org_id)
            if pref:
                return {
                    "organism_id": pref["organism_id"],
                    "allowed_models": pref["allowed_models"],
                    "created_at": pref.get("created_at"),
                    "updated_at": pref.get("updated_at"),
                }

            # Renvoie les valeurs par défaut si aucun document de préférence n'existe
            config = charger_config_modeles()
            # Aplatit les valeurs par défaut de tous les types
            defaults = config.get("defaults", {})
            default_models = []
            for model_list in defaults.values():
                default_models.extend(model_list)
            return {
                "organism_id": org_id,
                "allowed_models": default_models,
                "created_at": None,
                "updated_at": None,
            }
        except (PyMongoError, json.JSONDecodeError, FileNotFoundError) as e:
            logger.error(f"Erreur lors de la récupération des préférences pour l'organisme {org_id} : {e}")
            raise

    async def mettre_a_jour_preferences_organisme(self, org_id: str, allowed_models: list[str]) -> dict:
        """
        Met à jour les modèles autorisés pour un organisme.

        Args:
            org_id: ID de l'organisme
            allowed_models: Liste des ID de modèles autorisés pour cet organisme

        Returns:
            dict: Document de préférence mis à jour

        Raises:
            ValueError: Si des modèles invalides sont fournis
        """
        try:
            all_valid_models = set()
            modeles_inactifs = set()
            for model in self.obtenir_collection("models_config_db").find({}, {"model_id": 1, "is_active": 1}):
                if not model.get("model_id"):
                    continue
                all_valid_models.add(model["model_id"])
                if not model.get("is_active", True):
                    modeles_inactifs.add(model["model_id"])

            invalid_models = set(allowed_models) - all_valid_models
            if invalid_models:
                raise ValueError(f"Modèles invalides : {invalid_models}")

            # Un modèle désactivé ne peut pas être ajouté ; ceux déjà autorisés restent acceptés (sinon l'enregistrement serait bloqué)
            preference_actuelle = self.crud.obtenir_preference(org_id)
            deja_autorises = set(preference_actuelle["allowed_models"]) if preference_actuelle else set()
            nouveaux_inactifs = (set(allowed_models) & modeles_inactifs) - deja_autorises
            if nouveaux_inactifs:
                raise ValueError(f"Modèles désactivés : {nouveaux_inactifs}")

            result = self.crud.creer_ou_mettre_a_jour_preference(org_id, allowed_models)

            self.cache.invalider(org_id)

            return {
                "organism_id": result["organism_id"],
                "allowed_models": result["allowed_models"],
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
            }
        except PyMongoError as e:
            logger.error(f"Erreur lors de la mise à jour des préférences pour l'organisme {org_id} : {e}")
            raise

    async def creer_preferences_par_defaut(self, org_id: str) -> dict:
        """
        Crée le document de préférence par défaut pour un nouvel organisme.
        Définit allowed_models sur tous les modèles disponibles depuis la configuration.

        Args:
            org_id: ID de l'organisme

        Returns:
            dict: Document de préférence créé
        """
        try:
            config = charger_config_modeles()
            # Aplatit les valeurs par défaut de tous les types
            defaults = config.get("defaults", {})
            default_models = []
            for model_list in defaults.values():
                default_models.extend(model_list)

            # Crée en base
            result = self.crud.creer_ou_mettre_a_jour_preference(org_id, default_models)

            # Définit en cache
            self.cache.definir_modeles_autorises(org_id, default_models)
            logger.info(f"Préférences par défaut créées pour l'organisme {org_id} : {default_models}")

            return {
                "organism_id": result["organism_id"],
                "allowed_models": result["allowed_models"],
                "created_at": result.get("created_at"),
                "updated_at": result.get("updated_at"),
            }
        except (PyMongoError, json.JSONDecodeError, FileNotFoundError) as e:
            logger.error(f"Erreur lors de la création des préférences par défaut pour l'organisme {org_id} : {e}")
            raise

    async def supprimer_preferences_organisme(self, org_id: str) -> bool:
        """
        Supprime le document de préférence d'un organisme.

        Args:
            org_id: ID de l'organisme

        Returns:
            bool: True si un document a été supprimé, False sinon
        """
        try:
            deleted = self.crud.supprimer_preference(org_id)
            self.cache.invalider(org_id)
            if deleted:
                logger.info(f"Préférences supprimées pour l'organisme {org_id}")
            return deleted
        except PyMongoError as e:
            logger.error(f"Erreur lors de la suppression des préférences pour l'organisme {org_id} : {e}")
            return False


# Instance singleton
preferences_service = PreferencesService()
