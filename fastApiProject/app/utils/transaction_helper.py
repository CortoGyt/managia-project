"""
Transaction helper utilities for MongoDB operations.

Provides graceful fallback when replica set is not available.
"""
import os
from contextlib import contextmanager
from pymongo import MongoClient
from pymongo.client_session import ClientSession
from app.core.logger import get_logger

logger = get_logger(__name__)


def transactions_enabled() -> bool:
    """Check if transactions are enabled (replica set available)."""
    return os.getenv("DISABLE_TRANSACTIONS") != "1"


@contextmanager
def optional_transaction(mongo_client: MongoClient, session: ClientSession = None):
    """
    Context manager that wraps transaction logic with fallback.
    
    If transactions are disabled or fail, still performs operations without transaction.
    This allows tests to run even if replica set is not available.
    
    Usage:
        with optional_transaction(client) as session_or_none:
            if session_or_none:
                result = collection.find_one({}, session=session_or_none)
            else:
                result = collection.find_one({})
    """
    if not transactions_enabled():
        logger.debug("Transactions disabled - operations will execute without transaction wrapper")
        yield None
        return
    
    if session is None:
        session = mongo_client.start_session()
    
    try:
        with session.start_transaction():
            yield session
    except Exception as e:
        logger.warning(f"Transaction failed ({type(e).__name__}), retrying without transaction")
        # Retry operation without transaction
        yield None
    finally:
        if session:
            session.close()


def safe_transaction_start(mongo_client: MongoClient) -> ClientSession:
    """
    Start a transaction session with fallback.
    
    Returns a session that may or may not support transactions,
    depending on replica set availability.
    """
    if not transactions_enabled():
        logger.debug("Transactions disabled - returning session without transaction")
        return mongo_client.start_session()
    
    session = mongo_client.start_session()
    try:
        session.start_transaction()
    except Exception as e:
        logger.warning(f"Could not start transaction ({type(e).__name__}) - will proceed without")
        # Session is still valid, just not transactional
    
    return session
