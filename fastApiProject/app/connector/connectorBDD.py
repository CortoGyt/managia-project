import json
import os
from urllib.parse import quote_plus

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import OperationFailure
from passlib.context import CryptContext

from app.core.config import settings
from app.core.logger import get_logger

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
logger = get_logger(__name__)


class MongoAccess:
    _instance = None

    def __new__(cls):
        """
        Modèle Singleton pour garantir qu’une seule instance de la classe est créée.

        Returns:
            MongoAccess: L'instance de la classe.
        """
        if cls._instance is None:
            cls._instance = super(MongoAccess, cls).__new__(cls)
            user = settings.MONGO_DB_USERNAME
            pw = settings.MONGO_DB_PASSWORD
            db_name = settings.MONGO_DB_NAME
            host = os.getenv("MONGO_HOST", "mongodb")
            port = os.getenv("MONGO_PORT", "27017")
            try:
                logger.info(f"Connecting to MongoDB database '{db_name}'...")
                encoded_user = quote_plus(user)
                encoded_pw = quote_plus(pw)
                # Use SRV connection string for Atlas (host contains .mongodb.net), plain otherwise
                if "mongodb.net" in host:
                    actual_connection_string = f"mongodb+srv://{encoded_user}:{encoded_pw}@{host}/{db_name}?retryWrites=true&w=majority"
                    logger.debug(f"Connection string (masked): mongodb+srv://{encoded_user}:***@{host}/{db_name}")
                else:
                    actual_connection_string = f"mongodb://{encoded_user}:{encoded_pw}@{host}:{port}"
                    logger.debug(f"Connection string (masked): mongodb://{encoded_user}:***@{host}:{port}")
                cls._instance.client = MongoClient(actual_connection_string)
                cls._instance.db = cls._instance.client[db_name]
                # Test de connexion
                cls._instance.client.admin.command('ping')
                logger.info(f"Successfully connected to MongoDB")
            except OperationFailure as e:
                logger.error(f"MongoDB authentication failed: {e.details.get('errmsg', 'Unknown error')}")
                raise
            except Exception as e:
                logger.exception(f"Unexpected error connecting to MongoDB")
                raise
        return cls._instance

    @property
    def users_collection(self) -> Collection:
        return self.db["users_db"]

    @property
    def sessions_collection(self) -> Collection:
        return self.db["sessions_db"]

    @property
    def prompt_collection(self) -> Collection:
        return self.db["prompt_db"]

    @property
    def documentation_collection(self) -> Collection:
        return self.db["documentation_db"]

    @property
    def commentaire_collection(self) -> Collection:
        return self.db["commentaire_db"]

    @property
    def image_collection(self) -> Collection:
        return self.db["image_db"]

    @property
    def video_collection(self) -> Collection:
        return self.db["video_db"]

    @property
    def data_cleaning_db(self) -> Collection:
        return self.db["data_cleaning_db"]

    @property
    def organismes_collection(self) -> Collection :
        return self.db["organismes_db"]
    
    @property
    def group_collection(self) -> Collection :
        return self.db["group_db"]
    
    @property
    def facture_collection(self) -> Collection :
        return self.db["facture_db"]
    
    @property
    def models_config_collection(self) -> Collection :
        return self.db["models_config_db"]
        
    @property
    def preference_collection(self) -> Collection :
        return self.db["preference_db"]
    
    def initialize_db(self):
        """
        Initialise la base de données en créant les collections nécessaires si elles n'existent pas.

        Cette méthode vérifie si les collections requises existent déjà dans la base de données.
        Si une collection n'existe pas, elle est créée. Pour la collection 'documentation_db',
        les documents sont insérés après la création. Pour la collection 'users_db', les superadmins
        sont créés après la création de la collection.
        
        NOTE: No placeholder documents are used. Collections are created on first insert.
        """
        required_collections = ['users_db', 'sessions_db', 'prompt_db',
                                "documentation_db", "commentaire_db", "image_db", "video_db", 
                                "data_cleaning_db","organismes_db", "group_db", "facture_db", 
                                "models_config_db", "preference_db"]
        existing_collections = self.db.list_collection_names()

        for collection_name in required_collections:
            if collection_name not in existing_collections:
                logger.info(f"Collection '{collection_name}' en cours de création...")
                if collection_name == "documentation_db":
                    self.populate_documentation_collection()
                    logger.info(f"Collection '{collection_name}' créée et documents insérés avec succès.")
                elif collection_name == "users_db":
                    self.create_superadmin()
                    logger.info(f"Collection '{collection_name}' créée et superadmins créés avec succès.")
                elif collection_name == "models_config_db":
                    self.populate_models_config_collection()
                    logger.info(f"Collection '{collection_name}' créée et modèles insérés avec succès.")
                elif collection_name == "organismes_db":
                    self.populate_organismes_collection()
                    logger.info(f"Collection '{collection_name}' créée et organismes insérés avec succès.")
                else:
                    self.db.create_collection(collection_name)
                    logger.info(f"Collection '{collection_name}' créée.")
            else:
                logger.debug(f"Collection '{collection_name}' existe déjà.")
        
        # Create indexes after all collections are initialized
        self.create_indexes()
        logger.info("Database indexes created successfully.")

    def populate_documentation_collection(self):
        """
        Insère les liens de documentation dans la collection 'documentation_db'.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'doc_link.json')
        with open(json_path) as file:
            documentation_links = json.load(file)
        self.documentation_collection.insert_many(documentation_links)
        logger.info("Documents insérés dans 'documentation_db' avec succès.")

    def populate_models_config_collection(self):
        """
        Insère les configurations des modèles dans la collection 'models_config_db'.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'models_config.json')
        with open(json_path) as file:
            models_config = json.load(file)
        self.models_config_collection.insert_many(models_config)
        logger.info("Modèles insérés dans 'models_config_db' avec succès.")

    def populate_organismes_collection(self):
        """
        Insère les organismes dans la collection 'organismes_db'.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'organismes_seed.json')
        with open(json_path) as file:
            organismes = json.load(file)
        self.organismes_collection.insert_many(organismes)
        logger.info("Organismes insérés dans 'organismes_db' avec succès.")

    def create_superadmin(self):
        """
        Crée les superadmins dans la base de données.
        Credentials are read from SUPERADMIN_EMAIL / SUPERADMIN_PASSWORD env vars.
        """
        email = os.getenv("SUPERADMIN_EMAIL")
        password = os.getenv("SUPERADMIN_PASSWORD")
        if not email or not password:
            raise ValueError("SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD must be set in environment variables.")
        superadmin = {
            "email": email,
            "is_active": False,
            "roles": ["SuperAdmin"],
            "hashed_password": pwd_context.hash(password),
        }
        self.users_collection.insert_one(superadmin)
        logger.info("Superadmin créé avec succès.")

    def create_indexes(self):
        """
        Crée les index sur les collections MongoDB pour optimiser les performances.
        
        Les index sont créés sur les champs les plus fréquemment queryés:
        - users_db: email (unique - pour authentification), is_active
        - sessions_db: formateur_id, organization_id
        - prompt_db: user_email + created_at (composé pour tri)
        - video_db: user_email + created_at (composé pour tri)
        - image_db: user_email + created_at (composé pour tri)
        - documentation_db: categorie
        - data_cleaning_db: status
        - organismes_db: name (unique)
        - models_config_db: name (unique)
        """
        try:
            # users_db indexes
            self.users_collection.create_index("email", unique=True, sparse=True)
            self.users_collection.create_index("is_active")
            self.users_collection.create_index("organism_id")
            logger.info("Indexes créés pour users_db")
            
            # sessions_db indexes
            self.sessions_collection.create_index("formateur_id")
            self.sessions_collection.create_index("organization_id")
            self.sessions_collection.create_index("start_time")
            logger.info("Indexes créés pour sessions_db")
            
            # prompt_db indexes - composite index for user_email + created_at
            self.prompt_collection.create_index([("user_email", 1), ("created_at", -1)])
            self.prompt_collection.create_index("is_active")
            # Covers get_prompts_by_user_model_page() and get_prompts_by_user_model()
            self.prompt_collection.create_index([("user_email", 1), ("modelused", 1), ("page", 1), ("created_at", -1)])
            # Covers get_comparison_by_id() — avoids full collection scan
            self.prompt_collection.create_index("comparison_id", sparse=True)
            logger.info("Indexes créés pour prompt_db")
            
            # video_db indexes
            self.video_collection.create_index([("user_email", 1), ("created_at", -1)])
            logger.info("Indexes créés pour video_db")
            
            # image_db indexes
            self.image_collection.create_index([("user_email", 1), ("created_at", -1)])
            logger.info("Indexes créés pour image_db")
            
            # documentation_db indexes
            self.documentation_collection.create_index("categorie")
            logger.info("Indexes créés pour documentation_db")
            
            # data_cleaning_db indexes
            self.data_cleaning_db.create_index("status")
            logger.info("Indexes créés pour data_cleaning_db")
            
            # organismes_db indexes
            self.organismes_collection.create_index("name", unique=True, sparse=True)
            logger.info("Indexes créés pour organismes_db")
            
            # models_config_db indexes
            self.models_config_collection.create_index("name", unique=True, sparse=True)
            logger.info("Indexes créés pour models_config_db")
            
        except Exception as e:
            logger.error(f"Erreur lors de la création des index: {e}")
            raise

    def get_db_access(self):
        """
        Renvoie l'instance de la base de données.
        """
        return self.db
