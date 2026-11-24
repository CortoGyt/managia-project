import json
from datetime import datetime, timezone

from app.core.cache import cache
from app.core.config import charger_config_modeles
from app.core.logger import get_logger
from app.crud.base_crud import BaseCRUD
from app.utils.id_utils import vers_object_id
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class PreferenceCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.preference_collection

    def obtenir_preference(self, org_id: str) -> dict | None:
        """Récupère le document de préférence de l'organisme. Renvoie None si introuvable.

        Args:
            org_id: ID de l'organisme sous forme de chaîne

        Returns:
            Document de préférence ou None
        """
        try:
            # Convertit org_id en ObjectId pour des requêtes cohérentes en base (option C)
            org_id_obj = vers_object_id(org_id)
            pref = self.db.find_one({"organism_id": org_id_obj})
            return self._serialiser(pref)
        except ValueError as e:
            logger.error(f"Format de org_id invalide {org_id} : {e}")
            return None
        except PyMongoError as e:
            logger.error(f"Erreur lors de la récupération de la préférence pour l'organisme {org_id} : {type(e).__name__}: {e}")
            return None

    def creer_ou_mettre_a_jour_preference(self, org_id: str, allowed_models: list[str]) -> dict | None:
        """Upsert du document de préférence.

        Args:
            org_id: ID de l'organisme sous forme de chaîne
            allowed_models: Liste des ID de modèles autorisés

        Returns:
            Document de préférence mis à jour ou None
        """
        try:
            now = datetime.now(timezone.utc)
            # Convertit org_id en ObjectId pour un stockage cohérent en base (option C)
            org_id_obj = vers_object_id(org_id)
            pref = self.db.find_one_and_update(
                {"organism_id": org_id_obj},
                {
                    "$set": {
                        "allowed_models": allowed_models,
                        "updated_at": now
                    },
                    "$setOnInsert": {
                        "organism_id": org_id_obj,  # Garantit le stockage en tant qu'ObjectId
                        "created_at": now
                    }
                },
                upsert=True,
                return_document=True
            )
            return self._serialiser(pref)
        except ValueError as e:
            logger.error(f"Format de org_id invalide {org_id} : {e}")
            return None
        except PyMongoError as e:
            logger.error(f"Erreur lors de la création/mise à jour de la préférence pour l'organisme {org_id} : {type(e).__name__}: {e}")
            return None

    def supprimer_preference(self, org_id: str) -> bool:
        """Supprime le document de préférence d'un organisme.

        Args:
            org_id: ID de l'organisme sous forme de chaîne

        Returns:
            True si un document a été supprimé, False sinon
        """
        try:
            # Convertit org_id en ObjectId pour des requêtes cohérentes en base
            org_id_obj = vers_object_id(org_id)
            result = self.db.delete_one({"organism_id": org_id_obj})
            return result.deleted_count > 0
        except ValueError as e:
            logger.error(f"Format de org_id invalide {org_id} : {e}")
            return False
        except PyMongoError as e:
            logger.error(f"Erreur lors de la suppression de la préférence pour l'organisme {org_id} : {type(e).__name__}: {e}")
            return False

    def obtenir_modeles_autorises_organisme_sync(self, org_id: str) -> list[str]:
        """Récupère les modèles autorisés de façon synchrone (cache → base → valeurs par défaut).

        Utilisé par les contextes synchrones (ex. : session_service.py).
        C'est la logique principale ; la version asynchrone délègue à celle-ci.

        Args:
            org_id: ID de l'organisme sous forme de chaîne

        Returns:
            Liste des ID de modèles autorisés. Liste vide si aucune préférence et aucune valeur par défaut disponible.
        """
        # 1. Essaie d'abord le cache
        cached = cache.obtenir_modeles_autorises(org_id)
        if cached:
            logger.debug(f"Cache HIT pour l'organisme {org_id}")
            return cached

        # 2. Cache manqué → interroge la base (synchrone)
        pref = self.obtenir_preference(org_id)
        if pref:
            models = pref["allowed_models"]
            cache.definir_modeles_autorises(org_id, models)
            logger.debug(f"Cache MISS, chargé depuis la base pour l'organisme {org_id}")
            return models

        # 3. Aucun document → utilise les valeurs par défaut
        try:
            config = charger_config_modeles()
            defaults = []
            for model_list in config["defaults"].values():
                defaults.extend(model_list)

            # Si aucune valeur par défaut dans le fichier, tente de charger tous les modèles actifs depuis la base
            if not defaults:
                try:
                    models = self.mongo_access.modeles_config_collection.find({"is_active": True})
                    defaults = []
                    for m in models:
                        if m.get("model_id"):
                            defaults.append(m.get("model_id"))
                    logger.info(f"Aucune valeur par défaut dans le fichier de configuration, {len(defaults)} modèle(s) actif(s) chargé(s) depuis la base")
                except PyMongoError as db_e:
                    logger.warning(f"Impossible de charger les modèles depuis la base : {type(db_e).__name__}: {db_e}")

            cache.definir_modeles_autorises(org_id, defaults)
            logger.info(f"Aucune préférence pour l'organisme {org_id}, utilisation des valeurs par défaut : {defaults}")
            return defaults
        except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
            logger.error(f"Erreur lors du chargement des valeurs par défaut pour l'organisme {org_id} : {type(e).__name__}: {e}")
            return []

    async def obtenir_modeles_autorises_organisme(self, org_id: str) -> list[str]:
        """Récupère les modèles autorisés de façon asynchrone (cache → base → valeurs par défaut).

        Enveloppe asynchrone autour de obtenir_modeles_autorises_organisme_sync.
        Utilisé par les contextes asynchrones (ex. : middleware).
        """
        return self.obtenir_modeles_autorises_organisme_sync(org_id)


# Instance singleton
preferences_crud = PreferenceCRUD()
