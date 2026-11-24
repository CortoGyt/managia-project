"""
Models Configuration Service

Gère l’activation/désactivation des modèles et la récupération de tous les modèles.
"""

from datetime import datetime, timezone

from app.connector.connectorBDD import MongoAccess
from app.core.exceptions import AppException, ValidationException
from app.core.logger import get_logger
from app.crud.model_crud import ModelCRUD
from app.services.base import ServiceBase
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class ModelsConfigService(ServiceBase):
    """
    Service pour la gestion des configurations de modèles.
    Gère l’activation/désactivation des modèles.
    """

    def __init__(self):
        super().__init__()
        self.crud = ModelCRUD()
        self.mongo_access = MongoAccess()

    def obtenir_tous_les_modeles(self) -> list[dict]:
        """
        Récupère tous les modèles (actifs et inactifs) avec leur état actuel.
        Groupés et formatés pour l’interface utilisateur.
        """
        try:
            models = self.crud.lister_tous_les_modeles()
            result = []
            for m in models:
                result.append(self._formater_modele(m))
            return result
        except PyMongoError as e:
            logger.error(f"Erreur lors de la récupération de tous les modèles : {e!s}")
            raise AppException(
                message="Échec de la récupération des modèles",
                log_details=f"Erreur dans obtenir_tous_les_modeles : {e!s}"
            )
        except Exception as e:  # noqa: BLE001
            # INTENTIONNEL : solution de repli pour les erreurs que PyMongoError ne couvre pas (AttributeError,
            # TypeError, etc.); le message du client reste générique, les détails complets sont conservés dans log_details
            logger.error(f"Erreur inattendue lors de la récupération de tous les modèles : {e!s}")
            raise AppException(
                message="Échec de la récupération des modèles",
                log_details=f"Erreur inattendue dans obtenir_tous_les_modeles : {e!s}"
            )

    def basculer_modele(
        self,
        model_id: str,
        is_active: bool,
        disabled_reason: str | None = None,
        disabled_by: str | None = None
    ) -> dict:
        """
        Basculer l’état actif/inactif du modèle.

        Si désactivation (is_active=False), vérifie qu’aucune session active/à venir
        n’alloue actuellement ce modèle.

        Arguments :
            model_id : ID du modèle à basculer
            is_active : Nouvel état (True = actif, False = inactif)
            disabled_reason : Obligatoire si is_active est False ; raison de la désactivation
            disabled_by : Email de l’utilisateur effectuant l’action (pour l’audit)

        Retourne :
            Dictionnaire du modèle mis à jour

        Lève :
            ValidationException : Si model_id introuvable, ou si le modèle est utilisé par des sessions actives
            AppException : Si la mise à jour en base échoue
        """
        # Vérifie que le modèle existe
        model = self.crud.obtenir_modele_par_id(model_id)
        if not model:
            logger.warning(f"Modèle introuvable : {model_id}")
            raise ValidationException(
                message=f"Modèle '{model_id}' introuvable",
                log_details=f"Tentative de basculement d’un modèle non existant : {model_id}"
            )

        # Si désactivation, vérifier les sessions actives utilisant ce modèle
        if not is_active:
            active_sessions = self._trouver_sessions_utilisant_modele(model_id)
            if active_sessions:
                session_ids = []
                for s in active_sessions[:3]:
                    session_ids.append(str(s.get("_id", "?")))
                logger.warning(
                    f"Impossible de désactiver le modèle {model_id} : utilisé par {len(active_sessions)} session(s). "
                    f"Exemples : {', '.join(session_ids)}"
                )
                raise ValidationException(
                    message=f"Impossible de désactiver le modèle '{model_id}' : alloué activement à {len(active_sessions)} session(s) actuelle(s)/future(s)",
                    log_details=f"Modèle {model_id} utilisé par les sessions : {', '.join(session_ids)}"
                )

        # Met à jour en base
        try:
            success = self.crud.mettre_a_jour_etat_actif_modele(
                model_id,
                is_active,
                disabled_reason=disabled_reason if not is_active else None,
                disabled_by=disabled_by if not is_active else None,
                disabled_at=datetime.now(timezone.utc) if not is_active else None
            )
            if not success:
                raise AppException(
                    message="Échec de la mise à jour de l’état du modèle dans la base de données",
                    log_details=f"Échec de la mise à jour dans la base de données pour le modèle : {model_id}"
                )
        except PyMongoError as e:
            logger.error(f"Erreur lors de la mise à jour de l’état du modèle : {e!s}")
            raise AppException(
                message="Échec de la mise à jour de l’état du modèle",
                log_details=str(e)
            )

        # Retourner le modèle mis à jour
        updated_model = self.crud.obtenir_modele_par_id(model_id)
        return self._formater_modele(updated_model)

    def _formater_modele(self, model: dict) -> dict:
        """Formater le document du modèle MongoDB pour la réponse de l'API"""
        return {
            "model_id": model.get("model_id"),
            "display_name": model.get("display_name", model.get("model_id")),
            "description": model.get("description", ""),
            "type": model.get("type", "text"),
            "provider": model.get("provider", ""),
            "is_active": model.get("is_active", False),
            "endpoint": model.get("endpoint", ""),
            "disabled_reason": model.get("disabled_reason"),
            "disabled_by": model.get("disabled_by"),
            "disabled_at": model.get("disabled_at"),
        }

    def _trouver_sessions_utilisant_modele(self, model_id: str) -> list[dict]:
        """
        Trouver toutes les sessions actives/futures qui ont alloué ce modèle.

        Interroge sessions_collection pour :
        - model_allocation contient model_id
        - status = "En cours" (sessions actives)
        - start_time <= maintenant (démarré ou démarrant bientôt)
        - end_time > maintenant (non expiré)

        Args:
            model_id: ID du modèle à rechercher

        Returns:
            Liste des documents de session utilisant ce modèle

        Raises:
            AppException: Si la requête de la base de données échoue
        """
        try:
            now = datetime.now(timezone.utc)
            query = {
                "model_allocation": model_id,
                "status": "En cours",
                "start_time": {"$lte": now},
                "end_time": {"$gt": now}
            }

            sessions = list(self.mongo_access.sessions_collection.find(query))
            logger.debug(f"{len(sessions)} sessions actives utilisant le modèle {model_id} trouvées")
            return sessions

        except PyMongoError as e:
            logger.error(f"Erreur lors de la requête des sessions pour le modèle {model_id} : {e!s}")
            raise AppException(
                message="Échec de la vérification de l'utilisation des sessions",
                log_details=f"Erreur de base de données lors de la vérification des sessions : {e!s}"
            )
        except Exception as e:  # noqa: BLE001
            # INTENTIONNEL : capture de secours pour les erreurs que PyMongoError ne couvre pas (AttributeError,
            # TypeError, etc.) ; le message client reste générique, le détail complet est conservé dans log_details
            logger.error(f"Erreur inattendue lors de la vérification de l'utilisation des sessions : {e!s}")
            raise AppException(
                message="Échec de la vérification de l'utilisation des sessions",
                log_details=f"Erreur inattendue : {e!s}"
            )
