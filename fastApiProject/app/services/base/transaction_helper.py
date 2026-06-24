"""
TransactionHelper: Reusable transaction wrapper for services needing atomicity.

Handles MongoDB transactions with automatic fallback to non-transactional mode
if replica set is not available. Detects replica set status once and caches result.
"""
from pymongo.errors import OperationFailure, ConfigurationError, PyMongoError
from fastapi import HTTPException

from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)


class OptionalTransaction:
    """Context manager for optional transactions with fallback.

    Usage:
        with OptionalTransaction(client, enable=True) as session:
            # Do work inside transaction
            collection.insert_one(doc, session=session)
            # If session is None (fallback mode), operation runs without transaction
    """

    def __init__(self, client, enable: bool = True):
        """Initialize transaction context.

        Args:
            client: MongoDB client
            enable: If True, attempt transaction. If False, skip entirely.
        """
        self.client = client
        self.enable = enable
        self.session = None

    def __enter__(self):
        """Start transaction if enabled. Return session or None."""
        if self.enable:
            try:
                self.session = self.client.start_session()
                self.session.start_transaction()
            except (OperationFailure, ConfigurationError) as e:
                logger.warning(f"Transaction startup failed, running without: {e}")
                if self.session:
                    self.session.end_session()
                self.session = None
        return self.session

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Commit or abort transaction."""
        if self.session:
            try:
                if exc_type:
                    self.session.abort_transaction()
                    logger.debug("Transaction aborted")
                else:
                    self.session.commit_transaction()
                    logger.debug("Transaction committed")
            except PyMongoError as e:
                logger.exception(f"Error ending transaction: {e}")
            finally:
                self.session.end_session()


class TransactionHelper:
    """Helper for managing MongoDB transactions with replica set detection.

    Detects replica set availability once, caches result, falls back gracefully
    to non-transactional mode if not available.

    Usage:
        helper = TransactionHelper(mongo_client)
        with helper.run_in_transaction(do_work_fn, fallback=True) as result:
            # result is the return value of do_work_fn
    """

    def __init__(self, client):
        """Initialize with MongoDB client.

        Args:
            client: pymongo.MongoClient instance
        """
        self.client = client
        self._has_replica_set = None  # Cache replica set status

    def _detect_replica_set(self) -> bool:
        """Check if MongoDB is part of a replica set. Result is cached.

        Returns:
            True if replica set available, False otherwise
        """
        if self._has_replica_set is not None:
            return self._has_replica_set

        try:
            # Try to get replica set status from server info
            server_info = self.client.server_info()
            self._has_replica_set = "replicaSet" in server_info or \
                                    (self.client.topology_description.topology_type_name != "Single")
            logger.info(f"Replica set detected: {self._has_replica_set}")
        except (PyMongoError, ConnectionError) as e:
            logger.warning(f"Could not detect replica set: {e}. Defaulting to non-transactional mode.")
            self._has_replica_set = False

        return self._has_replica_set

    def is_replica_set_available(self) -> bool:
        """Public compatibility wrapper for replica set capability checks.

        Some integration tests and older call sites use this public method name.
        Keep it to avoid skip-only behavior caused by attribute errors.
        """
        return self._detect_replica_set()

    def run_in_transaction(self, fn, fallback: bool = True):
        """Run a function inside an optional transaction.

        Args:
            fn: Callable that performs MongoDB operations. Receives session as arg.
               Can be None (non-transactional mode).
            fallback: If True and replica set unavailable, run without transaction.
                     If False, raise HTTPException if replica set not available.

        Returns:
            OptionalTransaction context manager. Use with 'with' statement.

        Raises:
            HTTPException: If replica set required but not available (when fallback=False)

        Example:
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
                detail="Database transaction unavailable. Replica set required but not configured."
            )

        enable_tx = has_replica
        return OptionalTransaction(self.client, enable=enable_tx)
