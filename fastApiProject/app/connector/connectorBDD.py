import json
import os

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
            try:
                logger.info(f"Connecting to MongoDB database '{db_name}'...")
                # Don't expose password in logs
                connection_string = f"mongodb://{user}:***@mongodb:27017"
                logger.debug(f"Connection string (masked): {connection_string}")
                cls._instance.client = MongoClient(
                    f"mongodb://{user}:{pw}@mongodb:27017")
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
                print(f"Collection '{collection_name}' en cours de création...")
                if collection_name == "documentation_db":
                    self.populate_documentation_collection()
                    print(
                        f"Collection '{collection_name}' créée et documents insérés avec succès.")
                elif collection_name == "users_db":
                    self.create_superadmin()
                    print(
                        f"Collection '{collection_name}' créée et superadmins créés avec succès.")
                elif collection_name == "models_config_db":
                    self.populate_models_config_collection()
                    print(
                        f"Collection '{collection_name}' créée et modèles insérés avec succès.")
                elif collection_name == "organismes_db":
                    self.populate_organismes_collection()
                    print(
                        f"Collection '{collection_name}' créée et organismes insérés avec succès.")
                else:
                    self.db.create_collection(collection_name)
                    print(f"Collection '{collection_name}' créée.")
            else:
                print(f"Collection '{collection_name}' existe déjà.")

    def populate_documentation_collection(self):
        """
        Insère les liens de documentation dans la collection 'documentation_db'.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'doc_link.json')
        with open(json_path) as file:
            documentation_links = json.load(file)
        self.documentation_collection.insert_many(documentation_links)
        print("Documents insérés dans 'documentation_db' avec succès.")

    def populate_models_config_collection(self):
        """
        Insère les configurations des modèles dans la collection 'models_config_db'.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'models_config.json')
        with open(json_path) as file:
            models_config = json.load(file)
        self.models_config_collection.insert_many(models_config)
        print("Modèles insérés dans 'models_config_db' avec succès.")

    def populate_organismes_collection(self):
        """
        Insère les organismes dans la collection 'organismes_db'.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'organismes_seed.json')
        with open(json_path) as file:
            organismes = json.load(file)
        self.organismes_collection.insert_many(organismes)
        print("Organismes insérés dans 'organismes_db' avec succès.")

    def create_superadmin(self):
        """
        Crée les superadmins dans la base de données.
        """
        json_path = os.path.join(os.path.dirname(__file__), 'credentials.json')
        with open(json_path) as file:
            superadmins = json.load(file)
        for superadmin in superadmins:
            hashed_password = pwd_context.hash(superadmin['password'])
            superadmin['hashed_password'] = hashed_password
            del superadmin['password']
            self.users_collection.insert_one(superadmin)
        print("Superadmins créés avec succès.")

    def get_db_access(self):
        """
        Renvoie l'instance de la base de données.
        """
        return self.db
