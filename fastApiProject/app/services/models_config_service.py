"""
Models Configuration Service

Gère les opérations d’activation/désactivation des modèles, la récupération de tous les modèles,
et la synchronisation de la logique avec models_config.json.
"""

import json
import os
import subprocess
from datetime import datetime, timezone

from app.connector.connectorBDD import MongoAccess
from app.core.exceptions import AppException, ValidationException
from app.core.logger import get_logger
from app.crud.model_crud import ModelCRUD
from app.services.base import ServiceBase
from pymongo.errors import PyMongoError

logger = get_logger(__name__)

# Calculer des chemins, utiliser des chemins absolus pour éviter les problèmes avec la résolution de chemin relatifs
def _get_json_path():
    """Obtenez le chemin absolu vers models_config.json"""
    # Essayez d’utiliser __file__ à partir du module actuel
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        json_path = os.path.join(root, 'connector', 'models_config.json')
        if os.path.exists(json_path):
            return json_path
    except (OSError, FileNotFoundError):
        pass

    # Solution de repli : essayez à partir de PYTHONPATH ou des emplacements connus
    for base_path in ['/fastApiProject', '/app', os.getcwd()]:
        json_path = os.path.join(base_path, 'app', 'connector', 'models_config.json')
        if os.path.exists(json_path):
            return json_path

    # Retourner la meilleure estimation
    return os.path.join('/fastApiProject', 'app', 'connector', 'models_config.json')

def _get_sync_script():
    """Obtenez le chemin absolu vers sync_models_config.py"""
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        script = os.path.join(root, '..', 'scripts', 'sync_models_config.py')
        if os.path.exists(script):
            return script
    except (OSError, FileNotFoundError):
        pass

    # Solution de repli
    for base_path in ['/fastApiProject', '/app', os.getcwd()]:
        script = os.path.join(base_path, 'scripts', 'sync_models_config.py')
        if os.path.exists(script):
            return script

    return os.path.join('/fastApiProject', 'scripts', 'sync_models_config.py')

JSON_PATH = _get_json_path()
SYNC_SCRIPT = _get_sync_script()


class ModelsConfigService(ServiceBase):
    """
    Service pour la gestion des configurations de modèles.
    Gère l’activation/désactivation des modèles et la synchronisation avec la configuration JSON.
    """

    def __init__(self):
        super().__init__()
        self.crud = ModelCRUD()
        self.mongo_access = MongoAccess()

    def get_all_models(self) -> list[dict]:
        """
        Récupère tous les modèles (actifs et inactifs) avec leur état actuel.
        Groupés et formatés pour l’interface utilisateur.
        """
        try:
            models = self.crud.list_all_models()
            result = []
            for m in models:
                result.append(self._format_model(m))
            return result
        except PyMongoError as e:
            logger.error(f"Erreur lors de la récupération de tous les modèles : {e!s}")
            raise AppException(
                message="Échec de la récupération des modèles",
                log_details=f"Erreur dans get_all_models : {e!s}"
            )
        except Exception as e:  # noqa: BLE001
            # INTENTIONNEL : solution de repli pour les erreurs que PyMongoError ne couvre pas (AttributeError,
            # TypeError, etc.); le message du client reste générique, les détails complets sont conservés dans log_details
            logger.error(f"Erreur inattendue lors de la récupération de tous les modèles : {e!s}")
            raise AppException(
                message="Échec de la récupération des modèles",
                log_details=f"Erreur inattendue dans get_all_models : {e!s}"
            )

    def toggle_model(
        self,
        model_id: str,
        is_active: bool,
        disabled_reason: str | None = None,
        disabled_by: str | None = None
    ) -> dict:
        """
        Basculer l’état actif/inactif du modèle et déclencher la synchronisation.

        Si désactivation (is_active=False), vérifie qu’aucune session active/à venir
        n’alloue actuellement ce modèle.

        L'état est écrit d'abord en base, puis dans models_config.json : si le fichier ne peut pas être
        écrit, la base reprend son état d'avant et l'erreur est renvoyée.

        Arguments :
            model_id : ID du modèle à basculer
            is_active : Nouvel état (True = actif, False = inactif)
            disabled_reason : Obligatoire si is_active est False ; raison de la désactivation
            disabled_by : Email de l’utilisateur effectuant l’action (pour l’audit)

        Retourne :
            Dictionnaire du modèle mis à jour

        Lève :
            ValidationException : Si model_id introuvable, ou si le modèle est utilisé par des sessions actives
            AppException : Si la mise à jour en base ou dans le fichier JSON échoue (un échec de la
                synchronisation seule est seulement journalisé)
        """
        # Vérifie que le modèle existe
        model = self.crud.get_model_by_id(model_id)
        if not model:
            logger.warning(f"Modèle introuvable : {model_id}")
            raise ValidationException(
                message=f"Modèle '{model_id}' introuvable",
                log_details=f"Tentative de basculement d’un modèle non existant : {model_id}"
            )

        # Si désactivation, vérifier les sessions actives utilisant ce modèle
        if not is_active:
            active_sessions = self._find_sessions_using_model(model_id)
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
            success = self.crud.update_model_active_state(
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

        # Met à jour la configuration JSON ; si cela échoue, la base reprend son état d'avant
        try:
            self._update_json_config(model_id, is_active)
        except (AppException, FileNotFoundError, OSError) as e:
            logger.error(f"Erreur lors de la mise à jour de la configuration JSON : {e!s}")
            try:
                ancienne_date = model.get("disabled_at")
                if isinstance(ancienne_date, str):
                    ancienne_date = datetime.fromisoformat(ancienne_date)
                self.crud.update_model_active_state(
                    model_id,
                    bool(model.get("is_active")),
                    disabled_reason=model.get("disabled_reason"),
                    disabled_by=model.get("disabled_by"),
                    disabled_at=ancienne_date
                )
            except (PyMongoError, ValueError) as erreur_retour:
                logger.error(
                    f"Retour arrière impossible pour le modèle {model_id} : "
                    f"la base et models_config.json divergent ({erreur_retour!s})"
                )
            raise AppException(
                message="Échec de la mise à jour du fichier de configuration",
                log_details=str(e)
            )

        # Déclenche le script de synchronisation
        try:
            self._trigger_sync()
        except (OSError, FileNotFoundError, subprocess.CalledProcessError) as e:
            logger.error(f"Erreur lors du déclenchement de la synchronisation : {e!s}")
            # Ne pas échouer la synchronisation est secondaire par rapport à la mise à jour de la base de données
            logger.warning(f"La synchronisation peut avoir échoué pour le modèle {model_id}, mais la base de données a été mise à jour")

        # Retourner le modèle mis à jour
        updated_model = self.crud.get_model_by_id(model_id)
        return self._format_model(updated_model)

    def _format_model(self, model: dict) -> dict:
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

    def _find_sessions_using_model(self, model_id: str) -> list[dict]:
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

    def _update_json_config(self, model_id: str, is_active: bool):
        """
        Met à jour models_config.json avec le nouvel état is_active.

        Args:
            model_id: Modèle à mettre à jour
            is_active: Nouvel état
        """
        if not os.path.exists(JSON_PATH):
            logger.error(f"Fichier de configuration JSON introuvable : {JSON_PATH}")
            raise AppException(
                message="Fichier de configuration introuvable",
                log_details=f"models_config.json manquant à {JSON_PATH}"
            )

        try:
            with open(JSON_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)

            logger.debug(f"Configuration JSON chargée, type : {type(data)}")

            # Gère à la fois le format tableau et le format objet avec la clé "models"
            found = False
            models_list = []

            if isinstance(data, list):
                # Format : tableau direct de modèles
                logger.debug(f"La configuration est au format tableau avec {len(data)} éléments")
                models_list = data
            elif isinstance(data, dict):
                if 'models' in data:
                    # Format : objet avec la clé "models"
                    logger.debug(f"La configuration est un dictionnaire avec la clé 'models', {len(data['models'])} modèles")
                    models_list = data['models']
                else:
                    logger.error(f"Le dictionnaire de configuration a les clés : {list(data.keys())}")
                    raise ValidationException(
                        message="Structure de fichier de configuration invalide",
                        log_details=f"Le dictionnaire du fichier de configuration doit avoir la clé 'models'. A les clés : {list(data.keys())}"
                    )
            else:
                raise ValidationException(
                    message="Structure de fichier de configuration invalide",
                    log_details=f"Le fichier de configuration doit être un tableau ou un objet avec la clé 'models', obtenu {type(data)}"
                )

            # Met à jour le modèle dans la liste
            for model in models_list:
                if isinstance(model, dict) and (model.get('model_id') == model_id or model.get('model_path') == model_id):
                    model['is_active'] = is_active
                    found = True
                    break

            if not found:
                raise ValidationException(
                    message=f"Modèle '{model_id}' introuvable dans le fichier de configuration",
                    log_details=f"ID du modèle introuvable lors de la mise à jour du JSON : {model_id}"
                )

            # Réécrit le fichier
            with open(JSON_PATH, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

            logger.info(f"Configuration JSON mise à jour pour le modèle : {model_id}, is_active : {is_active}")

        except json.JSONDecodeError as e:
            logger.error(f"JSON invalide dans le fichier de configuration : {e!s}")
            raise AppException(
                message="Format de fichier de configuration invalide",
                log_details=f"Erreur de décodage JSON : {e!s}"
            )
        except (FileNotFoundError, OSError) as e:
            logger.error(f"Erreur lors de la mise à jour de la configuration JSON : {e!s}")
            raise AppException(
                message="Erreur lors de la mise à jour de la configuration JSON",
                log_details=str(e)
            )

    def _trigger_sync(self):
        """
        Déclenche sync_models_config.py --apply pour synchroniser le JSON avec MongoDB.
        """
        if not os.path.exists(SYNC_SCRIPT):
            logger.warning(f"Script de synchronisation introuvable : {SYNC_SCRIPT}")
            raise AppException(
                message="Script de synchronisation introuvable",
                log_details=f"sync_models_config.py manquant à {SYNC_SCRIPT}"
            )

        try:
            # Exécuter le script de synchronisation avec --apply
            env = os.environ.copy()
            # PYTHONPATH doit pointer vers /fastApiProject pour les imports de l'application
            # Extraire /fastApiProject depuis JSON_PATH qui est /fastApiProject/app/connector/models_config.json
            app_root = os.path.dirname(os.path.dirname(os.path.dirname(JSON_PATH)))  # Récupère /fastApiProject
            env['PYTHONPATH'] = app_root

            result = subprocess.run(
                ['python', SYNC_SCRIPT, '--apply'],
                capture_output=True,
                check=False,
                text=True,
                timeout=30,
                env=env
            )

            if result.returncode != 0:
                error_msg = result.stderr or "Erreur inconnue"
                logger.error(f"Échec du script de synchronisation : {error_msg}")
                raise AppException(
                    message="Échec du processus de synchronisation",
                    log_details=f"Le script de synchronisation a retourné {result.returncode} : {error_msg}"
                )

            logger.info("Synchronisation terminée avec succès")
            logger.debug(f"Sortie de la synchronisation : {result.stdout}")

        except subprocess.TimeoutExpired:
            logger.error("Le script de synchronisation a expiré")
            raise AppException(
                message="Le processus de synchronisation a expiré",
                log_details="sync_models_config.py a dépassé le délai de 30 s"
            )
        except (OSError, FileNotFoundError, subprocess.CalledProcessError) as e:
            logger.error(f"Erreur lors de l'exécution du script de synchronisation : {e!s}")
            raise AppException(
                message="Échec du déclenchement de la synchronisation",
                log_details=str(e)
            )
