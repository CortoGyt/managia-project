import json
import os
import threading
import time
from urllib.parse import quote_plus
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.core.logger import get_logger
from app.core.security import hash_password

logger = get_logger(__name__)

class MongoAccess:
    _instance = None
    _lock = threading.Lock()
    _MAX_RETRY_ATTEMPTS = 30  # Max retries on connection failure
    _RETRY_DELAY_SECONDS = 1  # Wait between retries

    def __new__(cls):
        """Clean Singleton: Only one connection pool allowed (thread-safe).

        Includes production safeguards:
        1. MONGO_HOST validation - raises error if missing/empty
        2. Retry logic - retries connection for up to 30 seconds on failure
        """
        if cls._instance is None:
            with cls._lock:
                # Double-check pattern: check again inside lock
                if cls._instance is None:
                    cls._instance = super(MongoAccess, cls).__new__(cls)

                    # Production safeguard #1: MONGO_HOST must be explicitly set
                    host = getattr(settings, "MONGO_HOST", None)
                    if not host:
                        error_msg = "MONGO_HOST environment variable is required but not set or empty. Check .env configuration."
                        logger.error(error_msg)
                        cls._instance = None
                        raise ValueError(error_msg)

                    try:
                        # Build URI using Pydantic settings
                        user = quote_plus(settings.MONGO_DB_USERNAME)
                        password = quote_plus(settings.MONGO_DB_PASSWORD)
                        db_name = settings.MONGO_DB_NAME

                        uri = f"mongodb://{user}:{password}@{host}/{db_name}?authSource=admin&directConnection=true"

                        # Production safeguard #2: Retry logic for MongoDB startup
                        # Handles slow startup or transient connection issues in production
                        client = None
                        last_error = None

                        for attempt in range(1, cls._MAX_RETRY_ATTEMPTS + 1):
                            try:
                                client = MongoClient(uri, serverSelectionTimeoutMS=5000)
                                # Test connection with ping
                                client.admin.command("ping")
                                logger.info(f"✓ MongoDB connected successfully on attempt {attempt}/{cls._MAX_RETRY_ATTEMPTS}")
                                break
                            except (ConnectionError, TimeoutError, OSError) as e:
                                last_error = e
                                if attempt < cls._MAX_RETRY_ATTEMPTS:
                                    logger.warning(
                                        f"MongoDB connection attempt {attempt}/{cls._MAX_RETRY_ATTEMPTS} failed. "
                                        f"Retrying in {cls._RETRY_DELAY_SECONDS}s... (error: {type(e).__name__})"
                                    )
                                    time.sleep(cls._RETRY_DELAY_SECONDS)
                                else:
                                    logger.error(
                                        f"MongoDB connection failed after {cls._MAX_RETRY_ATTEMPTS} attempts. "
                                        f"Last error: {last_error}"
                                    )

                        if client is None:
                            cls._instance = None
                            raise RuntimeError(
                                f"Failed to connect to MongoDB at {host} after {cls._MAX_RETRY_ATTEMPTS} attempts. "
                                f"Last error: {last_error}"
                            )

                        cls._instance.client = client
                        cls._instance.db = cls._instance.client[db_name]
                        logger.info(f"Database ready: {db_name}")
                    except (ConnectionError, TimeoutError, OSError) as e:
                        logger.error(f"Database connection failed: {e}")
                        cls._instance = None  # Reset on failed init for retry
                        raise
        return cls._instance

    # --- Properties: Standardized to '_collection' ---
    @property
    def users_collection(self) -> Collection: return self.db["users_db"]
    @property
    def sessions_collection(self) -> Collection: return self.db["sessions_db"]
    @property
    def prompt_collection(self) -> Collection: return self.db["prompt_db"]
    @property
    def video_collection(self) -> Collection: return self.db["video_db"]
    @property
    def image_collection(self) -> Collection: return self.db["image_db"]
    @property
    def documentation_collection(self) -> Collection: return self.db["documentation_db"]
    @property
    def organismes_collection(self) -> Collection: return self.db["organismes_db"]
    @property
    def models_config_collection(self) -> Collection: return self.db["models_config_db"]
    @property
    def preference_collection(self) -> Collection: return self.db["preference_db"]
    @property
    def commentaire_collection(self) -> Collection: return self.db["commentaire_db"]
    @property
    def facture_collection(self) -> Collection: return self.db["facture_db"]
    @property
    def group_collection(self) -> Collection: return self.db["group_db"]
    @property
    def session_templates_collection(self) -> Collection: return self.db["session_templates_db"]

    # --- Legacy Bridge ---
    def __getattr__(self, name):
        """Routes legacy .something_db calls to the correct collection."""
        if name.endswith("_db"):
            return self.db[name]
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def get_db_access(self):
        """Legacy method for ModelCRUD compatibility."""
        return self.db

    def initialize_db(self):
        """Systematic initialization: Collection -> Seeding -> Indexes."""
        seed_map = {
            "documentation_db": "doc_link.json",
            "models_config_db": "models_config.json",
            "organismes_db": "organismes_seed.json"
        }

        existing = self.db.list_collection_names()
        required = list(seed_map.keys()) + [
            "users_db", "sessions_db", "session_templates_db", "prompt_db", "image_db",
            "video_db", "commentaire_db", "facture_db", "preference_db",
            "group_db"
        ]

        for col_name in required:
            if col_name not in existing:
                if col_name == "users_db":
                    self.create_superadmin()
                elif col_name in seed_map:
                    self._load_seed(col_name, seed_map[col_name])
                else:
                    self.db.create_collection(col_name)

        # If seed-backed collections exist but are empty, reseed them.
        for col_name, seed_file in seed_map.items():
            if col_name in self.db.list_collection_names():
                if self.db[col_name].count_documents({}) == 0:
                    self._load_seed(col_name, seed_file)

        self.create_indexes()

    def _load_seed(self, col_name, filename):
        path = os.path.join(os.path.dirname(__file__), filename)
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    docs_to_insert = []
                    if data and isinstance(data, list):
                        docs_to_insert = data
                    elif isinstance(data, dict) and isinstance(data.get("models"), list):
                        docs_to_insert = data.get("models", [])

                    if docs_to_insert:
                        self.db[col_name].insert_many(docs_to_insert)
                        logger.info(f"Seeded {col_name}")
            except (PyMongoError, ValueError, TypeError, KeyError) as e:
                logger.error(f"Seeding error for {col_name}: {e}")

    def create_superadmin(self):
        email, pwd = settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD
        if email and pwd and not self.users_collection.find_one({"email": email}):
            self.users_collection.insert_one({
                "email": email,
                "hashed_password": hash_password(pwd),
                "roles": ["SuperAdmin"],
                "is_active": True,
                "is_configured": True
            })
            logger.info(f"Superadmin {email} created.")

    def create_indexes(self):
        try:
            self.users_collection.create_index("email", unique=True, sparse=True)
            self.prompt_collection.create_index([("user_email", 1), ("created_at", -1)])
            self.organismes_collection.create_index("name", unique=True, sparse=True)
            self.preference_collection.create_index([("organism_id", 1)], unique=True)
            logger.info("Indexes synchronized.")
        except PyMongoError as e:
            logger.error(f"Index sync failed: {e}")
