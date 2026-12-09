import json
import os
import threading
import time
from urllib.parse import quote_plus

from app.core.config import settings
from app.core.logger import get_logger
from app.core.security import hacher_mot_de_passe
from app.core.validators import valider_mot_de_passe
from pymongo import MongoClient
from pymongo.collation import Collation
from pymongo.collection import Collection
from pymongo.errors import NotPrimaryError, PyMongoError, ServerSelectionTimeoutError

logger = get_logger(__name__)

class MongoAccess:
    _instance = None
    _lock = threading.Lock()
    _MAX_RETRY_ATTEMPTS = int(os.getenv("MONGO_CONNECT_MAX_ATTEMPTS", "30"))  # Nombre maximal de tentatives en cas d'échec de connexion
    _RETRY_DELAY_SECONDS = 1  # Attente entre les tentatives

    def __new__(cls):
        """Singleton propre : un seul pool de connexions autorisé (thread-safe).

        Comprend des garde-fous de production :
        1. Validation de MONGO_HOST - lève une erreur si absent/vide
        2. Logique de nouvelle tentative - réessaie la connexion jusqu'à 30 fois en cas d'échec (environ 3 minutes au plus : 5 s d'attente du serveur et 1 s de pause par tentative)
        """
        if cls._instance is None:
            with cls._lock:
                # Schéma de double vérification : revérifie à l'intérieur du verrou
                if cls._instance is None:
                    cls._instance = super().__new__(cls)

                    # Garde-fou de production n°1 : MONGO_HOST doit être défini explicitement
                    host = getattr(settings, "MONGO_HOST", None)
                    if not host:
                        error_msg = "La variable d'environnement MONGO_HOST est requise mais absente ou vide. Vérifiez la configuration .env."
                        logger.error(error_msg)
                        cls._instance = None
                        raise ValueError(error_msg)

                    try:
                        # Construit l'URI à partir des paramètres Pydantic
                        user = quote_plus(settings.MONGO_DB_USERNAME)
                        password = quote_plus(settings.MONGO_DB_PASSWORD)
                        db_name = settings.MONGO_DB_NAME

                        uri = f"mongodb://{user}:{password}@{host}/{db_name}?authSource=admin&directConnection=true"

                        # Garde-fou de production n°2 : logique de nouvelle tentative pour le démarrage de MongoDB
                        # Gère les démarrages lents ou les problèmes de connexion transitoires en production
                        client = None
                        last_error = None

                        for attempt in range(1, cls._MAX_RETRY_ATTEMPTS + 1):
                            candidat = MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True)
                            try:
                                # Teste la connexion avec un ping
                                candidat.admin.command("ping")
                                client = candidat
                                logger.info(f"[OK] MongoDB connecté avec succès à la tentative {attempt}/{cls._MAX_RETRY_ATTEMPTS}")
                                break
                            except (ConnectionError, TimeoutError, OSError, ServerSelectionTimeoutError) as e:
                                candidat.close()
                                last_error = e
                                if attempt < cls._MAX_RETRY_ATTEMPTS:
                                    logger.warning(
                                        f"Échec de la tentative de connexion à MongoDB {attempt}/{cls._MAX_RETRY_ATTEMPTS}. "
                                        f"Nouvelle tentative dans {cls._RETRY_DELAY_SECONDS}s... (erreur : {type(e).__name__})"
                                    )
                                    time.sleep(cls._RETRY_DELAY_SECONDS)
                                else:
                                    logger.error(
                                        f"Échec de la connexion à MongoDB après {cls._MAX_RETRY_ATTEMPTS} tentatives. "
                                        f"Dernière erreur : {last_error}"
                                    )

                        if client is None:
                            cls._instance = None
                            raise RuntimeError(
                                f"Échec de la connexion à MongoDB sur {host} après {cls._MAX_RETRY_ATTEMPTS} tentatives. "
                                f"Dernière erreur : {last_error}"
                            )

                        # Vérifie le statut PRIMARY avant de continuer (disponibilité du replica set)
                        # Cela évite une NotPrimaryError lors de l'initialisation des collections/index
                        primary_verified = False
                        for attempt in range(1, cls._MAX_RETRY_ATTEMPTS + 1):
                            try:
                                status = client.admin.command("replSetGetStatus")
                                # Vérifie si le nœud est PRIMARY
                                if status.get("members", []):
                                    for member in status["members"]:
                                        if member.get("stateStr") == "PRIMARY":
                                            primary_verified = True
                                            logger.info(f"[OK] PRIMARY MongoDB détecté à la tentative {attempt}/{cls._MAX_RETRY_ATTEMPTS}")
                                            break
                                if primary_verified:
                                    break
                                if attempt < cls._MAX_RETRY_ATTEMPTS:
                                    logger.debug(
                                        f"PRIMARY pas encore prêt (tentative {attempt}/{cls._MAX_RETRY_ATTEMPTS}). "
                                        f"Nouvelle tentative dans {cls._RETRY_DELAY_SECONDS}s..."
                                    )
                                    time.sleep(cls._RETRY_DELAY_SECONDS)
                            except PyMongoError as e:
                                # replSetGetStatus peut échouer avec PyMongoError si le replica set n'est pas encore initialisé
                                # Capture ciblée : uniquement PyMongoError (NotFound, ServerSelectionTimeout, etc.)
                                if attempt < cls._MAX_RETRY_ATTEMPTS:
                                    logger.debug(
                                        f"Échec de la vérification du replica set (tentative {attempt}/{cls._MAX_RETRY_ATTEMPTS}) : {type(e).__name__}. "
                                        f"Nouvelle tentative dans {cls._RETRY_DELAY_SECONDS}s..."
                                    )
                                    time.sleep(cls._RETRY_DELAY_SECONDS)
                                else:
                                    logger.warning(
                                        f"Impossible de vérifier le statut PRIMARY après {cls._MAX_RETRY_ATTEMPTS} tentatives. "
                                        f"Poursuite avec prudence. Dernière erreur : {type(e).__name__}"
                                    )

                        cls._instance.client = client
                        cls._instance.db = cls._instance.client[db_name]
                        logger.info(f"Base de données prête : {db_name}")
                    except (ConnectionError, TimeoutError, OSError) as e:
                        logger.error(f"Échec de la connexion à la base de données : {e}")
                        cls._instance = None  # Réinitialise en cas d'échec d'initialisation pour permettre une nouvelle tentative
                        raise
        return cls._instance

    # --- Propriétés : standardisées en '_collection' ---
    @property
    def utilisateurs_collection(self) -> Collection: return self.db["users_db"]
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
    def modeles_config_collection(self) -> Collection: return self.db["models_config_db"]
    @property
    def reglages_collection(self) -> Collection: return self.db["reglages_db"]
    @property
    def preference_collection(self) -> Collection: return self.db["preference_db"]
    @property
    def commentaire_collection(self) -> Collection: return self.db["commentaire_db"]
    @property
    def facture_collection(self) -> Collection: return self.db["facture_db"]
    @property
    def consommation_collection(self) -> Collection: return self.db["consommation_db"]
    @property
    def groupe_collection(self) -> Collection: return self.db["group_db"]
    @property
    def session_templates_collection(self) -> Collection: return self.db["session_templates_db"]
    @property
    def compteurs_collection(self) -> Collection: return self.db["counters_db"]

    # --- Pont de compatibilité (legacy) ---
    def __getattr__(self, name):
        """Route les appels .something_db hérités vers la bonne collection."""
        if name.endswith("_db"):
            return self.db[name]
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def obtenir_acces_bdd(self):
        """Méthode héritée pour la compatibilité avec ModelCRUD."""
        return self.db

    def initialiser_bdd(self):
        """Initialisation systématique : collection -> amorçage -> index.

        Réessaie en cas de NotPrimaryError pour gérer les délais d'élection du replica set.
        """
        seed_map = {
            "documentation_db": "doc_link.json",
            "models_config_db": "models_config.json",
            "organismes_db": "organismes_seed.json"
        }

        # Logique de nouvelle tentative pour le délai d'élection du replica set
        # Capture spécifiquement NotPrimaryError quand le replica set est encore en cours d'élection
        max_retries = 30
        retry_delay = 1

        for attempt in range(1, max_retries + 1):
            try:
                existing = self.db.list_collection_names()
                break  # Succès, sort de la boucle de nouvelle tentative
            except PyMongoError as e:
                # PyMongoError inclut NotPrimaryError, ServerSelectionTimeoutError, etc.
                # Capture ciblée : les erreurs de timing du replica set sont des sous-classes de PyMongoError
                if isinstance(e, NotPrimaryError) and attempt < max_retries:
                    logger.debug(
                        f"NotPrimaryError pendant initialiser_bdd (tentative {attempt}/{max_retries}). "
                        f"Nouvelle tentative dans {retry_delay}s..."
                    )
                    time.sleep(retry_delay)
                else:
                    # Ce n'est pas une NotPrimaryError, ou c'est la dernière tentative
                    raise
        required = list(seed_map.keys()) + [
            "users_db", "sessions_db", "session_templates_db", "prompt_db", "image_db",
            "video_db", "commentaire_db", "facture_db", "preference_db",
            "group_db", "counters_db"
        ]

        for col_name in required:
            if col_name not in existing:
                if col_name in seed_map:
                    self._charger_donnees_initiales(col_name, seed_map[col_name])
                else:
                    self.db.create_collection(col_name)

        # Si les collections amorcées existent mais sont vides, les ré-amorce.
        for col_name, seed_file in seed_map.items():
            if col_name in self.db.list_collection_names() and self.db[col_name].count_documents({}) == 0:
                self._charger_donnees_initiales(col_name, seed_file)

        # Le SuperAdmin du .env est créé à chaque démarrage s'il n'existe pas encore
        self.creer_superadmin()

        self.creer_index()

    def _charger_donnees_initiales(self, col_name, filename):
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
                        logger.info(f"Amorçage effectué pour {col_name}")
            except (PyMongoError, ValueError, TypeError, KeyError) as e:
                logger.error(f"Erreur d'amorçage pour {col_name} : {e}")

    def creer_superadmin(self):
        """Crée le SuperAdmin décrit par le .env s'il n'existe pas encore (appelée à chaque démarrage)."""
        email, pwd = settings.SUPERADMIN_EMAIL, settings.SUPERADMIN_PASSWORD
        if not email or not pwd:
            if not self.utilisateurs_collection.find_one({"roles": "SuperAdmin"}):
                logger.warning(
                    "Aucun SuperAdmin en base et SUPERADMIN_EMAIL ou SUPERADMIN_PASSWORD absent du .env : "
                    "personne ne pourra se connecter"
                )
            return
        if self.utilisateurs_collection.find_one({"email": email}):
            return
        # Même règle que le reste de l'application : sinon le compte serait créé mais inutilisable
        valide, raison = valider_mot_de_passe(pwd)
        if not valide:
            logger.error(
                f"SuperAdmin {email} non créé : SUPERADMIN_PASSWORD refusé ({raison}). "
                "Corrigez-le (en local : les deux .env ; en prod : le secret GitHub), puis recréez l'API."
            )
            return
        try:
            self.utilisateurs_collection.insert_one({
                "email": email,
                "hashed_password": hacher_mot_de_passe(pwd),
                "prenom": settings.SUPERADMIN_PRENOM,
                "nom": settings.SUPERADMIN_NOM,
                # Matricule propre à chaque adresse : pas de collision si SUPERADMIN_EMAIL change
                "matricule": f"SUPERADMIN-{email.split('@')[0].upper()}",
                "roles": ["SuperAdmin"],
                "is_active": True,
                "is_configured": True
            })
            logger.info(f"Superadmin {email} créé.")
        except PyMongoError as e:
            logger.error(f"Création du SuperAdmin {email} impossible : {e}")

    def creer_index(self):
        indexes = [
            (self.utilisateurs_collection, "email", {"unique": True, "sparse": True}),
            (self.utilisateurs_collection, "matricule", {"unique": True, "sparse": True}),
            (self.prompt_collection, [("user_email", 1), ("created_at", -1)], {}),
            (self.organismes_collection, "org_code", {"unique": True, "name": "unique_org_code"}),
            (self.preference_collection, [("organism_id", 1)], {"unique": True}),
            (self.facture_collection, "numero", {"unique": True, "partialFilterExpression": {"numero": {"$type": "string"}}}),
            (self.consommation_collection, "request_id", {"unique": True, "partialFilterExpression": {"request_id": {"$type": "string"}}}),
            (self.consommation_collection, [("organism_id", 1), ("finalisee_at", -1)], {}),
            (self.consommation_collection, [("organism_id", 1), ("created_at", -1)], {}),
            (self.consommation_collection, [("user_email", 1), ("created_at", -1)], {}),
            (self.consommation_collection, [("created_at", -1)], {}),
            # Contrôle de budget (à chaque génération) : statut dans l'index pour ne lire que les lignes utiles,
            # montant en dernière clé pour faire la somme sans lire les documents (test de charge du 09/12/2026)
            (self.consommation_collection, [("organism_id", 1), ("statut", 1), ("finalisee_at", -1), ("cost_usd_micros", 1)], {}),
            (self.consommation_collection, [("organism_id", 1), ("statut", 1), ("created_at", -1), ("reserved_usd_micros", 1)], {}),
            (self.consommation_collection, [("user_email", 1), ("statut", 1), ("finalisee_at", -1), ("cost_usd_micros", 1)], {}),
            (self.consommation_collection, [("user_email", 1), ("statut", 1), ("created_at", -1), ("reserved_usd_micros", 1)], {}),
            (self.image_collection, [("user_email", 1), ("created_at", -1)], {}),
            (self.video_collection, [("user_email", 1), ("created_at", -1)], {}),
            (self.sessions_collection, [("start_time", 1), ("end_time", 1)], {}),
            # Même règle que GroupService._verifier_nom_disponible : un nom par organisme, sans tenir compte de la casse
            (self.groupe_collection, [("organism_id", 1), ("name", 1)], {"unique": True, "collation": Collation(locale="fr", strength=2)}),
            # Filtres de chaque liste et du résolveur de droits (visibilité des groupes, des sessions, des utilisateurs)
            (self.groupe_collection, [("membres", 1)], {}),
            (self.sessions_collection, [("formateur_id", 1)], {}),
            (self.sessions_collection, [("organization_id", 1)], {}),
            (self.sessions_collection, [("group_id", 1)], {}),
            (self.utilisateurs_collection, [("organism_id", 1)], {}),
        ]
        echecs = 0
        for collection, cles, options in indexes:
            try:
                collection.create_index(cles, **options)
            except PyMongoError as e:
                echecs += 1
                logger.error(f"Échec de la création de l'index {cles} sur {collection.name} : {e}")
        if echecs == 0:
            logger.info("Index synchronisés.")
