import json
import os
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.core.logger import get_logger
from app.core.security import hash_password

logger = get_logger(__name__)

class MongoAccess:
    _instance = None

    def __new__(cls):
        """Implements Singleton pattern to ensure one DB connection pool."""
        if cls._instance is None:
            cls._instance = super(MongoAccess, cls).__new__(cls)
            try:
                # Initialize connection using settings
                cls._instance.client = MongoClient(settings.MONGODB_URL)
                cls._instance.db = cls._instance.client[settings.MONGODB_DB_NAME]
                logger.info(f"Connected to MongoDB: {settings.MONGODB_DB_NAME}")
            except Exception as e:
                logger.error(f"Failed to connect to MongoDB: {e}")
                raise
        return cls._instance

    # --- Collection Properties ---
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
    def data_cleaning_collection(self) -> Collection: return self.db["data_cleaning_db"]
    
    @property
    def organismes_collection(self) -> Collection: return self.db["organismes_db"]
    
    @property
    def models_config_collection(self) -> Collection: return self.db["models_config_db"]
    
    @property
    def preference_collection(self) -> Collection: return self.db["preference_db"]

    # --- Initialization Logic ---

    def initialize_db(self):
        """Orchestrates the creation of collections, seeding, and indexing."""
        required_collections = [
            'users_db', 'sessions_db', 'prompt_db', 'documentation_db', 
            'image_db', 'video_db', 'data_cleaning_db', 'organismes_db', 
            'models_config_db', 'preference_db'
        ]
        existing_collections = self.db.list_collection_names()

        for col_name in required_collections:
            if col_name not in existing_collections:
                logger.info(f"Initializing collection: {col_name}")
                self._seed_collection(col_name)
            else:
                logger.debug(f"Collection '{col_name}' already exists.")
        
        # Always run index creation to ensure DB performance
        self.create_indexes()

    def _seed_collection(self, col_name: str):
        """Handles initial data insertion for specific collections."""
        try:
            if col_name == "documentation_db":
                self._load_json_to_col('doc_link.json', self.documentation_collection)
            elif col_name == "models_config_db":
                self._load_json_to_col('models_config.json', self.models_config_collection)
            elif col_name == "organismes_db":
                self._load_json_to_col('organismes_seed.json', self.organismes_collection)
            elif col_name == "users_db":
                self.create_superadmin()
            else:
                self.db.create_collection(col_name)
        except Exception as e:
            logger.error(f"Failed to seed {col_name}: {e}")

    def _load_json_to_col(self, filename: str, collection: Collection):
        """Helper to load JSON files from the local directory."""
        path = os.path.join(os.path.dirname(__file__), filename)
        if not os.path.exists(path):
            logger.warning(f"Seed file missing: {path}")
            return
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if data:
                collection.insert_many(data)

    def create_superadmin(self):
        """Creates the initial superadmin user from environment variables."""
        email = os.getenv("SUPERADMIN_EMAIL")
        password = os.getenv("SUPERADMIN_PASSWORD")

        if not email or not password:
            logger.warning("SUPERADMIN_EMAIL/PASSWORD not set. Skipping user creation.")
            return

        user_exists = self.users_collection.find_one({"email": email})
        if not user_exists:
            self.users_collection.insert_one({
                "email": email,
                "hashed_password": hash_password(password),
                "role": "superadmin",
                "is_active": True
            })
            logger.info(f"Superadmin {email} created successfully.")

    def create_indexes(self):
        """Defines all database indexes for performance and uniqueness."""
        try:
            # Users & Auth
            self.users_collection.create_index("email", unique=True, sparse=True)
            self.users_collection.create_index("organism_id")

            # Prompts (Most heavily queried)
            self.prompt_collection.create_index([("user_email", 1), ("created_at", -1)])
            self.prompt_collection.create_index([
                ("user_email", 1), ("modelused", 1), ("page", 1), ("created_at", -1)
            ])
            self.prompt_collection.create_index("comparison_id", sparse=True)

            # Assets
            self.video_collection.create_index([("user_email", 1), ("created_at", -1)])
            self.image_collection.create_index([("user_email", 1), ("created_at", -1)])

            # Configuration
            self.organismes_collection.create_index("name", unique=True, sparse=True)
            self.models_config_collection.create_index("name", unique=True, sparse=True)
            
            logger.info("All database indexes verified/created.")
        except PyMongoError as e:
            logger.error(f"Error creating indexes: {e}")

    def get_db_access(self):
        return self.db