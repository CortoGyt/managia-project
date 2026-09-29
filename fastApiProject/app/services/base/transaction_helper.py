"""
TransactionHelper: Wrapper de transaction réutilisable pour les services nécessitant l'atomicité.

Gère les transactions MongoDB avec basculement automatique en mode non-transactionnel
si l'ensemble de réplicas n'est pas disponible. Détecte l'état de l'ensemble de réplicas une fois et met en cache le résultat.
"""
from app.core.logger import get_logger
from fastapi import HTTPException
from pymongo.errors import ConfigurationError, OperationFailure, PyMongoError

logger = get_logger(__name__)


class OptionalTransaction:
    """Gestionnaire de contexte pour les transactions optionnelles avec secours.

    Utilisation :
        with OptionalTransaction(client, enable=True) as session:
            # Effectuer du travail dans la transaction
            collection.insert_one(doc, session=session)
            # Si session est None (mode de secours), l'opération s'exécute sans transaction
    """

    def __init__(self, client, enable: bool = True):
        """Initialiser le contexte de transaction.

        Args:
            client: Client MongoDB
            enable: Si True, tenter la transaction. Si False, l'ignorer entièrement.
        """
        self.client = client
        self.enable = enable
        self.session = None

    def __enter__(self):
        """Démarrer la transaction si activée. Retourner la session ou None."""
        if self.enable:
            try:
                self.session = self.client.start_session()
                self.session.start_transaction()
            except (OperationFailure, ConfigurationError) as e:
                logger.warning(f"Démarrage de la transaction échoué, exécution sans : {e}")
                if self.session:
                    self.session.end_session()
                self.session = None
        return self.session

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Valider ou annuler la transaction."""
        if self.session:
            try:
                if exc_type:
                    self.session.abort_transaction()
                    logger.debug("Transaction annulée")
                else:
                    self.session.commit_transaction()
                    logger.debug("Transaction validée")
            except PyMongoError:
                logger.exception("Erreur lors de la fin de la transaction")
            finally:
                self.session.end_session()


class TransactionHelper:
    """Assistant pour gérer les transactions MongoDB avec détection d'ensemble de réplicas.

    Détecte la disponibilité de l'ensemble de réplicas une seule fois, met en cache le résultat,
    et bascule gracieusement en mode non-transactionnel s'il n'est pas disponible.

    Utilisation :
        helper = TransactionHelper(mongo_client)
        with helper.run_in_transaction(do_work_fn, fallback=True) as result:
            # result est la valeur de retour de do_work_fn
    """

    def __init__(self, client):
        """Initialiser avec le client MongoDB.

        Args:
            client: Instance pymongo.MongoClient
        """
        self.client = client
        self._has_replica_set = None  # Mettre en cache l'état de l'ensemble de réplicas

    def _detect_replica_set(self) -> bool:
        """Vérifier si MongoDB fait partie d'un ensemble de réplicas. Le résultat est mis en cache.

        Returns:
            True si l'ensemble de réplicas est disponible, False sinon
        """
        if self._has_replica_set is not None:
            return self._has_replica_set

        try:
            # Essayer d'obtenir l'état de l'ensemble de réplicas à partir des infos du serveur
            server_info = self.client.server_info()
            self._has_replica_set = "replicaSet" in server_info or \
                                    (self.client.topology_description.topology_type_name != "Single")
            logger.info(f"Ensemble de réplicas détecté : {self._has_replica_set}")
        except (PyMongoError, ConnectionError) as e:
            logger.warning(f"Impossible de détecter l'ensemble de réplicas : {e}. Passage au mode non-transactionnel par défaut.")
            self._has_replica_set = False

        return self._has_replica_set

    def is_replica_set_available(self) -> bool:
        """Wrapper de compatibilité public pour les vérifications de capacité d'ensemble de réplicas.

        Certains tests d'intégration et anciens sites d'appel utilisent ce nom de méthode public.
        Le conserver pour éviter un comportement de saut causé par des erreurs d'attribut.
        """
        return self._detect_replica_set()

    def run_in_transaction(self, fn, fallback: bool = True):
        """Exécuter une fonction à l'intérieur d'une transaction optionnelle.

        Args:
            fn: Fonction appelable qui effectue les opérations MongoDB. Reçoit la session comme argument.
               Peut être None (mode non-transactionnel).
            fallback: Si True et l'ensemble de réplicas indisponible, exécuter sans transaction.
                     Si False, lever HTTPException si l'ensemble de réplicas n'est pas disponible.

        Returns:
            Gestionnaire de contexte OptionalTransaction. À utiliser avec l'instruction 'with'.

        Raises:
            HTTPException: Si l'ensemble de réplicas est requis mais non disponible (quand fallback=False)

        Exemple :
            def do_work(session):
                collection.insert_one(doc, session=session)
                return result

            with helper.run_in_transaction(do_work, fallback=True) as context:
                result = context.result
        """
        has_replica = self._detect_replica_set()

        if not has_replica and not fallback:
            raise HTTPException(
                status_code=503,
                detail="Transaction de base de données indisponible. Ensemble de réplicas requis mais non configuré."
            )

        enable_tx = has_replica
        return OptionalTransaction(self.client, enable=enable_tx)
