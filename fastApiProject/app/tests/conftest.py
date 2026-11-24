"""
Fixtures pytest partagées et configuration pour les tests API.
Optimisé pour la vitesse et une authentification fiable dans les environnements CI.
"""

# ============================================================================
# CRITIQUE : Définir APP_ENV=test AVANT tout import
# ============================================================================
# Cela doit s'exécuter AVANT l'importation de config.py, afin que le niveau de module de config.py
# _charger_env_par_couches() charge correctement .env.test au lieu de .env de base
import logging
import os
import socket
import traceback
from typing import ClassVar

os.environ["APP_ENV"] = "test"
os.environ["DISABLE_RATE_LIMIT"] = "1"  # Désactive la limitation de débit dans les tests par défaut
os.environ["MONGO_CONNECT_MAX_ATTEMPTS"] = "1"  # Une seule tentative de connexion MongoDB dans les tests : échec rapide si la pile est arrêtée

import sys
import time
from datetime import datetime, timezone

import pytest
from bson import ObjectId
from starlette.testclient import TestClient

# Assure que les tests utilisent le Mongo mappé à l'hôte lorsqu'ils s'exécutent localement/CI où
# le nom d'hôte du service `mongodb` peut ne pas être résolvable depuis le lanceur de tests.
os.environ.setdefault('MONGO_HOST', os.getenv('MONGO_HOST', '127.0.0.1'))

# Redis : hors Docker, le nom de service `redis` n'est pas résolvable. Sans ce repli, chaque requête qui
# touche le cache attendait ~20-27 s (socket_connect_timeout=10 + retry_on_timeout) avant de basculer,
# d'où des tests de 30 s chacun. Le port 6379 étant publié sur l'hôte, on bascule sur 127.0.0.1 quand
# `redis` ne se résout pas. Une valeur explicite (autre que `redis`) est toujours respectée.
if os.environ.get("REDIS_HOST", "redis") == "redis":
    try:
        socket.gethostbyname("redis")
    except OSError:
        os.environ["REDIS_HOST"] = "127.0.0.1"

# Assure que les tests utilisent par défaut le mailer en mode dry-run sauf si les identifiants SES sont explicitement définis
# (Pas de configuration Mailgun dans les tests ; privilégier SES ou le comportement dry-run.)

# Assure que le répertoire `fastApiProject` est dans sys.path afin que les tests puissent importer
# le package en tant que `fastApiProject` lorsque pytest est exécuté depuis la racine du dépôt.
HERE = os.path.abspath(os.path.dirname(__file__))
FASTAPI_PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
if FASTAPI_PROJECT not in sys.path:
    sys.path.insert(0, FASTAPI_PROJECT)

# Utiliser des imports absolus pour la compatibilité
from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from app.core.security import hacher_mot_de_passe

logger = get_logger(__name__)

# Constantes pour des tests cohérents
# ID_GROUPE_TEST est fixe (et non généré à chaque import) : conftest.py est parfois chargé deux fois
# sous deux noms de module différents (app.tests.conftest / fastApiProject.app.tests.conftest selon le
# cwd d'invocation de pytest) ; un ObjectId() aléatoire désynchroniserait le groupe réellement inséré
# en base (par l'instance utilisée par les fixtures) de la valeur lue par l'autre instance.
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId('69c2ab6efc63cb82d941e920')

# ============================================================================
# SUIVI DES DOCUMENTS (NETTOYAGE)
# ============================================================================

class DocumentTracker:
    # Valide les noms de collections MongoAccess (sans suffixe _collection ou _db)
    VALID_COLLECTIONS: ClassVar[set[str]] = {
        "utilisateurs",
        "sessions",
        "prompt",
        "video",
        "image",
        "documentation",
        "organismes",
        "modeles_config",
        "preference",
        "commentaire",
        "facture",
        "consommation",
        "groupe",
        "session_templates",
    }

    def __init__(self):
        self.tracked_docs: dict[str, list[ObjectId]] = {}

    def suivre_document(self, collection_name: str, doc_id: ObjectId) -> None:
        """
        Suit un document pour le nettoyage. Valide le nom de la collection par rapport aux propriétés connues de MongoAccess.

        Lève immédiatement une ValueError si collection_name ne correspond pas aux propriétés de MongoAccess,
        transformant ce type de bug en échec de test instantané.
        """
        # VALIDATION : Vérifie le nom de la collection par rapport à l'ensemble connu
        if collection_name not in self.VALID_COLLECTIONS:
            invalid_msg = (
                f"[ERREUR] NOM DE COLLECTION INVALIDE DANS LE SUIVI : '{collection_name}'\n"
                f"   Collections valides : {sorted(self.VALID_COLLECTIONS)}\n"
                f"   Il s'agit probablement d'un bug : les noms de collections doivent correspondre aux propriétés de MongoAccess sans le suffixe '_db'.\n"
                f"   Exemples : suivre_document('utilisateurs', id) PAS suivre_document('utilisateurs_db', id)\n"
                f"             suivre_document('organismes', id) PAS suivre_document('organismes_db', id)"
            )
            raise ValueError(invalid_msg)

        if collection_name not in self.tracked_docs:
            self.tracked_docs[collection_name] = []
        if doc_id not in self.tracked_docs[collection_name]:
            self.tracked_docs[collection_name].append(doc_id)

    def nettoyer_documents_suivis(self, mongo_access: MongoAccess) -> None:
        log = logging.getLogger("conftest")
        log.info(f"=== CLEANUP START === tracked_docs={self.tracked_docs}")

        for collection_name, doc_ids in self.tracked_docs.items():
            if not doc_ids:
                log.info(f"  passer à côté de {collection_name}: pas de documents à nettoyer")
                continue

            collection = getattr(mongo_access, f"{collection_name}_collection", None)
            attr_name = f"{collection_name}_collection"
            log.info(f"  Recherche de l'attribut : {attr_name}")
            log.info(f"  Collection obtenue : {collection is not None} (type : {type(collection).__name__ if collection is not None else 'None'})")

            if collection is not None:  # Les collections pyMongo de PyMongo ne supportent pas bool()
                # Conversion intelligente des IDs : les ObjectIds restent tels quels, les chaînes restent des chaînes
                # Cela gère à la fois les ObjectIds de MongoDB et les chaînes UUID
                cleaned_ids = []
                for doc_id in doc_ids:
                    if isinstance(doc_id, ObjectId):
                        cleaned_ids.append(doc_id)
                    elif isinstance(doc_id, str):
                        # essayer de convertir si cela ressemble à un hex (MongoDB ObjectId)
                        # 1. On vérifie d'abord la longueur
                        if len(doc_id) == 24:

                            # 2. On prépare une liste pour stocker les caractères valides
                            caracteres_valides = []

                            # 3. On boucle sur chaque caractère du doc_id
                            for c in doc_id:
                                if c in '0123456789abcdefABCDEF':
                                    caracteres_valides.append(c)

                            # 4. Si tous les caractères étaient bons, les deux longueurs sont égales
                            if len(caracteres_valides) == 24:
                                print("Valide")
                            try:
                                converted = ObjectId(doc_id)
                                cleaned_ids.append(converted)
                                log.info(f"    Chaîne convertie '{doc_id}' en ObjectId : {converted}")
                            except Exception as e:  # noqa: BLE001
                                log.warning(f"    Échec de la conversion de '{doc_id}' : {e}, utilisation en tant que chaîne")
                                cleaned_ids.append(doc_id)
                        else:
                            log.info(f"    La chaîne '{doc_id}' ne ressemble pas à un hex ObjectId, conservée en tant que chaîne")
                            cleaned_ids.append(doc_id)
                    else:
                        log.info(f"    Type inconnu {type(doc_id).__name__} : {doc_id}")
                        cleaned_ids.append(doc_id)

                log.info(f"  les IDs finaux nettoyés pour {collection_name}: {len(cleaned_ids)} IDs (types: {[type(x).__name__ for x in cleaned_ids]})")

                if cleaned_ids:
                    try:
                        query = {"_id": {"$in": cleaned_ids}}
                        log.info(f"  Exécution de delete_many avec {len(cleaned_ids)} IDs")
                        result = collection.delete_many(query)
                        log.info(f"  Résultat de la suppression : deleted_count={result.deleted_count}")

                        # VÉRIFIE que la suppression a réellement fonctionné
                        remaining = collection.count_documents(query)
                        log.info(f"  Vérification : {remaining} documents correspondent encore à la requête")
                        if remaining > 0:
                            log.error(f"   ATTENTION : La suppression a été signalée comme réussie mais {remaining} documents existent encore !")
                    except Exception as e:
                        log.warning(f"  erreur lors du nettoyage de {collection_name}: {e}", exc_info=True)
            else:
                log.warning(f"  Propriété de collection '{attr_name}' introuvable sur {type(mongo_access).__name__}")

        self.tracked_docs.clear()
        log.info("=== CLEANUP END === tracked_docs cleared")

        self.tracked_docs.clear()

def suivre_utilisateurs_par_email(mongo_access: MongoAccess, suivi_documents: DocumentTracker, emails: list) -> None:
    """
    Fonction d'aide pour suivre les utilisateurs par e-mail pour le nettoyage.
    Utilisez ceci après que les points de terminaison de l'API ont créé des utilisateurs (par exemple, importation CSV, gestion des utilisateurs).

    Exemple :
        suivre_utilisateurs_par_email(mongo_access, suivi_documents, ["alice@test.com", "bob@test.com"])
    """
    for email in emails:
        user_doc = mongo_access.utilisateurs_collection.find_one({"email": email})
        if user_doc and user_doc.get("_id"):
            suivi_documents.suivre_document("utilisateurs", user_doc["_id"])

# ============================================================================
# FIXTURES À PORTÉE DE SESSION (Exécutées UNE SEULE FOIS par session de test)
# ============================================================================


def pytest_addoption(parser):
    parser.addoption(
        "--run-smoke-mail",
        action="store_true",
        default=False,
        help="lancer les tests d'intégration de smoke mail",
    )
    parser.addoption(
        "--run-smoke-mail-real",
        action="store_true",
        default=False,
        help="Autoriser les envois réels dans les tests de smoke mail (à utiliser avec --run-smoke-mail)",
    )


@pytest.fixture(scope="session")
def mongo_access_session():
    """accès partagé MongoDB pour la configuration au niveau de la session."""
    return MongoAccess()

def _initialiser_replica_set_mongodb(mongo_client):
    """Initialiser MongoDB en tant que replica set à nœud unique pour le support des transactions dans les tests."""

    try:
        # vérifié si le replica set est déjà initialisé
        repl_status = mongo_client.admin.command("replSetGetStatus")
        logger.info(f"[OK] Replica set MongoDB déjà initialisé : {repl_status.get('set', 'unknown')}")
        return True
    except Exception as init_check_err:  # noqa: BLE001
        logger.debug(f"Replica set pas encore initialisé : {init_check_err}")
        # Pas encore initialisé, procéder à l'initialisation

    try:
        logger.info("→ En attente que MongoDB soit prêt...")
        host = os.getenv("MONGO_HOST", "mongodb")

        # Attend jusqu'à 30 secondes que MongoDB soit complètement prêt
        for attempt in range(30):
            try:
                mongo_client.admin.command("ping")
                logger.info(f"[OK] ping MongoDB réussi à la tentative {attempt + 1}")
                break
            except Exception:
                if attempt < 29:
                    time.sleep(1)
                else:
                    raise

        logger.info("→ Initialisation du replica set MongoDB à nœud unique...")

        initiate_config = {
            "_id": "rs0",
            "members": [
                {"_id": 0, "host": f"{host}:27017"}
            ]
        }
        logger.debug(f"  Config: {initiate_config}")

        mongo_client.admin.command("replSetInitiate", initiate_config)

        # Attend jusqu'à 20 secondes que le replica set se stabilise
        logger.info("→ En attente que le replica set se stabilise...")
        for attempt in range(20):
            time.sleep(1)
            try:
                repl_status = mongo_client.admin.command("replSetGetStatus")
                if repl_status.get('ok') == 1.0:
                    primary_ready = any(
                        m.get('state') == 1 for m in repl_status.get('members', [])
                    )
                    if primary_ready:
                        logger.info(f"[OK] Replica set MongoDB après {attempt + 1}s")
                        return True
            except Exception as wait_err:  # noqa: BLE001
                logger.debug(f"  En attente... essais {attempt + 1}: {wait_err}")

        logger.warning("[WARNING] Le replica set peut ne pas être entièrement prêt, mais on continue quand même")
        return True
    except Exception as e:
        logger.error(f"[FAIL] Échec de l'initialisation du replica set : {type(e).__name__}: {e}")
        logger.error("  Les transactions NE fonctionneront PAS dans les tests !")
        if os.getenv("REQUIRE_TRANSACTIONS") == "1":
            # CI : on refuse d'ignorer silencieusement les tests qui exigent des transactions
            raise RuntimeError(
                "REQUIRE_TRANSACTIONS=1 : le replica set MongoDB est indisponible, "
                "la suite ne peut pas s'exécuter sans transactions"
            ) from e
        return False

@pytest.fixture(scope="session")
def vider_base_de_test(mongo_access_session):
    """
    Session-scoped fixture qui efface la base de données de test au début de chaque session de test.

    S'exécute UNE FOIS avant tous les tests (lorsqu'il est utilisé par une autre fixture).
    SÉCURITÉ : Une assertion stricte que le nom de la base de données cible se termine par '_test' empêche la suppression accidentelle
    des bases de données de production (managia, testdb, etc.).

    Workflow:
    1. Initialiser le replica set pour le support des transactions
    2. Vérifier que la base de données cible est uniquement destinée aux tests (suffixe _test)
    3. Supprimer l'intégralité de la base de données pour garantir un état vierge
    4. Journaliser clairement ce qui a été fait
    """
    mongo = mongo_access_session

    # Étape 1 : assurer que le replica set est prêt
    logger.info("→ Initialisation du replica set pour l'isolation de la base de données de test...")
    replica_set_ready = _initialiser_replica_set_mongodb(mongo.client)
    if not replica_set_ready:
        logger.warning("[WARNING] Initialisation du replica set incomplète ; on continue quand même")
    else:
        logger.info("[OK] Replica set MongoDB prêt")

    # Étape 2 : Récupérer le nom de la base de données configurée à partir de l'environnement
    db_name = os.getenv("MONGO_DB", "unknown").strip()

    # CHECK DE SECURITE: Refuse de supprimer si le nom de la base de données n'indique pas qu'il s'agit d'une base de test
    if not db_name.endswith("_test"):
        error_msg = (
            f"VIOLATION DE SÉCURITÉ : impossible d'effacer la base de données '{db_name}'   "
            f"seules les bases de données se terminant par '_test' sont autorisées. "
            f"Cela empêche la suppression accidentelle des données de production. "
            f"Variable d'environnement MONGO_DB actuelle : {os.getenv('MONGO_DB', 'NON DÉFINIE')}. "
            f"Attendu : managia_test ou un suffixe _test similaire."
        )
        logger.error(f"[FAIL] {error_msg}")
        raise ValueError(error_msg)

    # Étape 3 : Vérification explicite avant la suppression, journaliser le nom exact de la base de données
    logger.info(f"[OK] VÉRIFICATION DE LA SUPPRESSION DE LA BASE DE DONNÉES : Base de données cible = '{db_name}' (se termine par '_test'? {db_name.endswith('_test')})")
    # NE PAS CONTINUER AU-DELÀ DE CE POINT TANT QUE L'UTILISATEUR N'A PAS CONFIRMÉ LA VALEUR DU NOM DE LA BASE DE DONNÉES JOURNALISÉE

    # Étape 4 : Drop la base de données de test pour garantir un état propre
    try:
        logger.info(f"→ Suppression de la base de données '{db_name}' (isolation des tests)...")
        mongo.client.drop_database(db_name)
        logger.info(f"[OK] Base de données '{db_name}' supprimée pour un test propre   toutes les collections ont été supprimées")
    except Exception as e:
        logger.error(f"[FAIL] Échec de la suppression de la base de données '{db_name}': {type(e).__name__}: {e}")
        raise

@pytest.fixture(scope="session", autouse=True)
def preparer_utilisateurs_de_test(mongo_access_session, vider_base_de_test):
    """Créer les 4 utilisateurs de test une seule fois au début de la session."""
    mongo = mongo_access_session

    # Initialiser le replica set pour la prise en charge des transactions (DOIT être terminé avant les tests)
    replica_set_ready = _initialiser_replica_set_mongodb(mongo.client)
    if not replica_set_ready:
        logger.warning("[AVERTISSEMENT] REPLICA SET NON PRÊT - Les transactions seront DÉSACTIVÉES dans les tests")
        # Marquer globalement que les transactions ne sont PAS disponibles
        os.environ["DISABLE_TRANSACTIONS"] = "1"
    else:
        logger.info("[OK] REPLICA SET PRÊT - Transactions ACTIVÉES")
        os.environ.pop("DISABLE_TRANSACTIONS", None)

    # Essais des opérations DB, mais si MongoDB est inaccessible, ignorer la configuration afin que les
    # tests d'intégration conditionnels puissent être collectés sans nécessiter de DB.
    try:
        test_emails = [
            "test.superadmin@test.com",
            "test.admin@test.com",
            "test.formateur@test.com",
            "test.forme@test.com"
        ]

        # 1. Création de l'organisme de test (ObjectId dans la DB, chaînes dans l'API)
        result = mongo.organismes_collection.replace_one({"_id": ID_ORG_TEST}, {
            "_id": ID_ORG_TEST,
            "nom": "Test Organization",
            "adresse": "1 Test Street",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": "TESTORG_SESSION",
            "created_at": datetime.now(timezone.utc)
        }, upsert=True)
        logger.info(f"[OK] Organisme de test créé : {ID_ORG_TEST} (matched={result.matched_count}, modified={result.modified_count}, upserted_id={result.upserted_id})")
        print(f"[OK] SETUP : organisme de test créé : {ID_ORG_TEST}", file=sys.stderr)

        # On conserve une référence de groupe déterministe disponible pour les utilisateurs de test.
        mongo.groupe_collection.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$setOnInsert": {
                "_id": ID_GROUPE_TEST,
                "name": "test-group",
                "organism_id": ID_ORG_TEST,
                "created_at": datetime.now(timezone.utc),
            }},
            upsert=True,
        )

        # 2. Création des utilisateurs de test
        test_users = [
            {"email": "test.superadmin@test.com", "roles": ["SuperAdmin"], "organism_id": None, "matricule": "TEST-SA-001"},
            {"email": "test.admin@test.com", "roles": ["Admin"], "organism_id": ID_ORG_TEST, "matricule": "TEST-AD-001"},
            {"email": "test.formateur@test.com", "roles": ["Formateur"], "group_id": ID_GROUPE_TEST, "organism_id": ID_ORG_TEST, "matricule": "TEST-FO-001"},
            {"email": "test.forme@test.com", "roles": ["Formé"], "group_id": ID_GROUPE_TEST, "organism_id": ID_ORG_TEST, "matricule": "TEST-FM-001"},
        ]

        created_users = {}
        for user in test_users:
            user_data = {
                "email": user["email"],
                "hashed_password": hacher_mot_de_passe("testtest"),
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": user["roles"][0],  # Utiliser le rôle comme prénom pour une identification facile
                "roles": user["roles"],
                # Stocker organism_id en tant qu'ObjectId (None pour SuperAdmin, ID_ORG_TEST pour les autres)
                "organism_id": user.get("organism_id"),
                "matricule": user.get("matricule"),  # Distinction par rôle à partir de test_users
                "created_at": datetime.now(timezone.utc)
            }
            if "group_id" in user:
                user_data["group_id"] = user["group_id"]

            mongo.utilisateurs_collection.replace_one(
                {"email": user["email"]},
                user_data,
                upsert=True,
            )
            db_user = mongo.utilisateurs_collection.find_one({"email": user["email"]})
            created_users[user["roles"][0].lower()] = db_user

        yield created_users

        # Nettoyage : Supprimer exactement ce que nous avons créé (inconditionnel, sans comparaison de snapshot)
        try:
            mongo.organismes_collection.delete_one({"_id": ID_ORG_TEST})
            for email in test_emails:
                mongo.utilisateurs_collection.delete_one({"email": email})
            mongo.groupe_collection.delete_one({"_id": ID_GROUPE_TEST})
        except Exception as e:  # noqa: BLE001
            logger.error(f"Échec du nettoyage des fixtures de test (utilisateurs/org/groupe) : {e}")
    except Exception as e:  # noqa: BLE001
        # Logger et continuer, certaines exécutions de tests (smoke uniquement) peuvent ne pas avoir Mongo disponible
        logger.warning(f"Configuration des tests DB ignorée : {e}")
        yield {}

@pytest.fixture(scope="session")
def preparer_modeles_de_test(vider_base_de_test, mongo_access_session):
    """Seed les modèles de test dans modeles_config_collection une fois au début de la session.

    Dépend de vider_base_de_test pour s'assurer que la base de données est d'abord effacée, puis insère les modèles complets.
    """
    try:
        mongo = mongo_access_session

        # Seed test models correspondant à model_config.json
        test_models = [
            {
                "model_id": "gpt-4o-mini",
                "model_path": "gpt-4o-mini",
                "provider": "openai",
                "type": "text",
                "display_name": "GPT-4o Mini",
                "description": "OpenAI's efficient text model for fast responses",
                "endpoint": "https://api.edenai.run/v2/text/generation/",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "mistral-small",
                "model_path": "mistral-small",
                "provider": "google",
                "type": "text",
                "display_name": "Mistral Small",
                "description": "Google's fast multimodal model",
                "endpoint": "https://api.edenai.run/v2/text/generation/",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "mistral-small",
                "model_path": "small",
                "provider": "mistral",
                "type": "text",
                "display_name": "Mistral Small",
                "description": "Mistral's compact and efficient text model",
                "endpoint": "https://api.edenai.run/v2/text/generation/",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "dall-e-3",
                "model_path": "dall-e-3",
                "provider": "openai",
                "type": "image",
                "display_name": "DALL-E 3",
                "description": "OpenAI's image generation model",
                "endpoint": "https://api.edenai.run/v2/image/generation/",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "amazon-nova-reel-1-0",
                "model_path": "amazon.nova-reel-v1:0",
                "provider": "amazon",
                "type": "video",
                "display_name": "Amazon Nova Reel 1.0",
                "description": "Amazon's video generation model",
                "endpoint": "https://api.edenai.run/v2/video/generation_async/",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            }
        ]

        model_ids = []
        for model in test_models:
            model_ids.append(model["model_id"])
        original_models_by_id = {}
        for existing_model in mongo.modeles_config_collection.find({"model_id": {"$in": model_ids}}):
            original_models_by_id[existing_model["model_id"]] = existing_model

        for model in test_models:
            mongo.modeles_config_collection.update_one(
                {"model_id": model["model_id"]},
                {"$set": model},
                upsert=True
            )

        # Vérifier que les modèles ont été insérés
        inserted_count = mongo.modeles_config_collection.count_documents({"model_id": {"$in": model_ids}})
        print(f"[OK] preparer_modeles_de_test a inséré {inserted_count} modèles dans la DB", file=sys.stderr)
        logger.info(f"preparer_modeles_de_test : {inserted_count} modèles insérés")

        yield test_models

        # Restaurer les documents originaux s'ils existaient avant les tests ; sinon supprimer les insertions réservées aux tests.
        for model in test_models:
            model_id = model["model_id"]
            original_model = original_models_by_id.get(model_id)
            if original_model:
                restore_doc = dict(original_model)
                restore_doc.pop("_id", None)
                mongo.modeles_config_collection.update_one(
                    {"model_id": model_id},
                    {"$set": restore_doc},
                    upsert=True,
                )
            else:
                mongo.modeles_config_collection.delete_one({"model_id": model_id})
    except Exception as e:
        print(f"[ÉCHEC] preparer_modeles_de_test A ÉCHOUÉ : {e}", file=sys.stderr)
        traceback.print_exc()
        logger.error(f"preparer_modeles_de_test a échoué : {e}")
        raise

@pytest.fixture(scope="session", autouse=True)
def preparer_preferences_organisme_de_test(mongo_access_session, preparer_utilisateurs_de_test, preparer_modeles_de_test):
    """Création des préférences par défaut pour l'organisation de test avec tous les modèles autorisés.

    Dépend de preparer_modeles_de_test pour s'assurer que les documents de modèles complets (avec le champ type)
    sont insérés avant l'exécution de cette fixture.
    """
    mongo = mongo_access_session

    print("\n" + "="*80, file=sys.stderr)
    print("[FIXTURE] DÉMARRAGE DE preparer_preferences_organisme_de_test", file=sys.stderr)
    print("="*80, file=sys.stderr)

    try:
        # Récupérer tous les modèles actifs (preparer_modeles_de_test les a déjà insérés)
        # REMARQUE : preparer_modeles_de_test est maintenant une dépendance, donc les modèles complets avec le champ 'type' existent
        active_models = list(mongo.modeles_config_collection.find({"is_active": True}))
        allowed_model_ids = []
        for model in active_models:
            if model.get("model_id"):
                allowed_model_ids.append(model["model_id"])
        print(f"[OK] {len(allowed_model_ids)} modèles actifs trouvés : {allowed_model_ids}", file=sys.stderr)
        logger.info(f"{len(allowed_model_ids)} modèles actifs trouvés en base : {allowed_model_ids}")

        # Si la requête échoue ou ne renvoie rien, c'est une erreur - nous ne devrions PAS avoir de modèles incomplets
        if not allowed_model_ids:
            print("[ÉCHEC] ERREUR : Aucun modèle actif dans la DB après preparer_modeles_de_test ! Les modèles n'ont pas été insérés.", file=sys.stderr)
            logger.error("Aucun modèle actif trouvé dans la DB après l'exécution de la dépendance preparer_modeles_de_test")
            raise RuntimeError("preparer_modeles_de_test n'a pas réussi à insérer les modèles")
    except Exception as e:
        print(f"[ÉCHEC] Échec de la requête des modèles : {e}", file=sys.stderr)
        logger.error(f"Échec de la requête des modèles : {e}")
        raise

    try:
        # Créer/met à jour les préférences avec tous les modèles actifs autorisés
        mongo.preference_collection.update_one(
            {"organism_id": ID_ORG_TEST},
            {
                "$set": {
                    "organism_id": ID_ORG_TEST,
                    "allowed_models": allowed_model_ids,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc)
                }
            },
            upsert=True
        )
        print(f"[OK] Création des préférences pour l'organisation {ID_ORG_TEST} avec les modèles : {allowed_model_ids}", file=sys.stderr)
        logger.info(f"Créé les préférences pour l'organisation {ID_ORG_TEST} avec les modèles : {allowed_model_ids}")
    except Exception as e:  # noqa: BLE001
        print(f"[ÉCHEC] Échec de la configuration des préférences : {e}", file=sys.stderr)
        logger.error(f"Échec de la configuration des préférences : {e}")
        # Assurez-vous d'avoir des modèles même si la création échoue
        logger.warning(f"Utilisation directe des modèles de secours : {allowed_model_ids}")

    print("[OK] FIXTURE : preparer_preferences_organisme_de_test TERMINÉE", file=sys.stderr)
    print("="*80 + "\n", file=sys.stderr)

    # Toujours yield, même si la configuration des préférences a échoué
    yield

    # Nettoyage : Supprime exactement ce que nous avons créé (inconditionnel, sans comparaison de snapshot)
    try:
        mongo.preference_collection.delete_one({"organism_id": ID_ORG_TEST})
    except Exception as e:  # noqa: BLE001
        logger.error(f"Échec du nettoyage des préférences : {e}")

    try:
        for model_id in allowed_model_ids:
            mongo.modeles_config_collection.delete_one({"model_id": model_id})
    except Exception as e:  # noqa: BLE001
        logger.error(f"Échec du nettoyage des models_config : {e}")

@pytest.fixture
def client():
    # Importer `app` paresseusement pour éviter d'initialiser l'application complète (et
    # les connexions MongoDB) pendant la collecte pytest pour les tests conditionnels/d'intégration
    # qui peuvent être ignorés en fonction des indicateurs d'environnement.
    #
    # CORRECTIF : utiliser TestClient en tant que context manager pour déclencher les événements
    # lifespan de FastAPI (notamment app.state.model_crud = ModelCRUD() dans main.py). Sans le
    # `with`, le lifespan ne s'exécute jamais et app.state.model_crud n'existe pas, ce qui fait
    # échouer silencieusement le contournement SuperAdmin dans PreferenceMiddleware
    # (_obtenir_tous_les_modeles_actifs) avec une AttributeError avalée, retombant sur allowed_models=[].
    from main import app
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session", autouse=True)
def preparer_env_edenai_factice():
    """définir une fausse clé API EdenAI pour empêcher les appels HTTP réels à edenai.com."""
    original_key = os.environ.get("EDENAI_API_KEY")
    os.environ["EDENAI_API_KEY"] = "test-key-fake-not-real-prevents-real-calls"  # pragma: allowlist secret
    yield
    if original_key is not None:
        os.environ["EDENAI_API_KEY"] = original_key
    else:
        os.environ.pop("EDENAI_API_KEY", None)



@pytest.fixture(scope="session")
def tokens_de_connexion(preparer_utilisateurs_de_test):
    """Logs dans tous les utilisateurs de test une fois. Utilise un client jetable pour éviter de polluer le client partagé avec des cookies d'authentification."""
    tokens = {}
    if not preparer_utilisateurs_de_test:
        return tokens

    from main import app
    with TestClient(app) as login_client:
        for role_key, user in preparer_utilisateurs_de_test.items():
            key = "student" if role_key == "formé" else role_key
            try:
                response = login_client.post(
                    "/auth/token",
                    data={"username": user["email"], "password": "testtest"}
                )
                if response.status_code == 200:
                    tokens[key] = response.json()["access_token"]
                else:
                    logger.warning(f"Échec de la connexion de l'utilisateur {key} ({user['email']}) : statut={response.status_code}")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Erreur de connexion de l'utilisateur {key} : {e}")

        # assurer que le token formateur est présent (nécessaire pour les tests test_preferences_endpoints.py)
        # BOUGÉ À L'INTÉRIEUR du bloc `with` pour corriger le bug de portée
        if "formateur" not in tokens and preparer_utilisateurs_de_test.get("formateur"):
            logger.warning("Token formateur manquant - nouvelle tentative de connexion pour formateur")
            try:
                user = preparer_utilisateurs_de_test["formateur"]
                response = login_client.post(
                    "/auth/token",
                    data={"username": user["email"], "password": "testtest"}
                )
                if response.status_code == 200:
                    tokens["formateur"] = response.json()["access_token"]
                    logger.info("Token formateur créé avec succès lors de la nouvelle tentative")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Échec de la création du token formateur même lors de la nouvelle tentative : {e}")

    return tokens



# ============================================================================
# FIXTURES À PORTÉE DE FONCTION (Exécuté pour CHAQUE test)
# ============================================================================

@pytest.fixture(scope="function")
def mongo_access():
    return MongoAccess()

@pytest.fixture(scope="function")
def suivi_documents():
    return DocumentTracker()

@pytest.fixture(autouse=True)
def nettoyer_apres_test(mongo_access, suivi_documents):
    yield
    suivi_documents.nettoyer_documents_suivis(mongo_access)

# ============================================================================
# FIXTURES UTILITAIRES
# ============================================================================

@pytest.fixture
def org_id_str():
    """Retourne l'ID de l'organisation de test sous forme de chaîne."""
    return str(ID_ORG_TEST)


@pytest.fixture
def objectid_valide_mais_absent():
    """Retourne un ObjectId valide qui n'existe pas dans la base de données."""
    return str(ObjectId())


# ============================================================================
# FIXTURES DE DONNÉES CSV DE TEST (partagées entre tous les types de tests)
# ============================================================================

@pytest.fixture
def csv_valide():
    """Contenu CSV valide pour l'importation d'utilisateurs avec les noms de colonnes corrects."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Python101,DUPONT,Jean,jean.dupont@test.com,MARTIN,Alice,alice.martin@test.com
Python101,DUPONT,Jean,jean.dupont@test.com,BERNARD,Bob,bob.bernard@test.com
Python102,SMITH,Marie,marie.smith@test.com,GARCIA,Carlos,carlos.garcia@test.com"""


@pytest.fixture
def csv_doublons():
    """CSV avec des emails d'élèves en double (devrait échouer la validation)."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Python101,DUPONT,Jean,jean.dupont@test.com,MARTIN,Alice,alice.martin@test.com
Python101,SMITH,Marie,marie.smith@test.com,MARTIN,Alice,alice.martin@test.com
Python102,JOHNSON,Bob,bob.johnson@test.com,GARCIA,Carlos,carlos.garcia@test.com"""


@pytest.fixture
def csv_bad_organisme():
    """CSV avec des lignes - note : la validation de l'organisme se fait à l'étape de confirmation, pas à l'aperçu."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
BadOrg,DUPONT,Jean,jean.dupont@test.com,MARTIN,Alice,alice.martin@test.com
BadOrg,SMITH,Marie,marie.smith@test.com,BERNARD,Bob,bob.bernard@test.com"""


@pytest.fixture
def csv_sans_champ_mot_de_passe():
    """CSV avec des colonnes requises manquantes (simule un téléchargement avec un format incorrect)."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM
Python101,DUPONT,Jean,jean.dupont@test.com,MARTIN
Python101,SMITH,Marie,marie.smith@test.com,BERNARD"""


# ============================================================================
# FIXTURES DE PRÉFÉRENCES (partagées entre tous les types de tests)
# ============================================================================

@pytest.fixture
def id_organisme_de_test():
    """Génère un ID d'organisation de test sous forme d'ObjectId."""
    return ObjectId()


@pytest.fixture
def headers_superadmin(tokens_de_connexion):
    return {"Authorization": f"Bearer {tokens_de_connexion.get('superadmin')}"}


# ============================================================================
# FIXTURES PARTAGÉES (tests d'endpoint et d'intégration)
# ============================================================================

# ============================================================================
# FIXTURES DE REQUÊTE/RÉPONSE
# ============================================================================

@pytest.fixture
def identifiants_superadmin():
    """Fournit les identifiants par défaut du superadmin."""
    return {
        "email": "test.superadmin@test.com",
        "password": "testtest"  # pragma: allowlist secret
    }


@pytest.fixture
def formateur_credentials():
    """Fournit les identifiants par défaut du formateur."""
    return {
        "email": "test.formateur@test.com",
        "password": "testtest"  # pragma: allowlist secret
    }


@pytest.fixture
def entetes_superadmin(tokens_de_connexion):
    """Fournit les en-têtes d'authentification pour l'utilisateur superadmin avec le contexte de l'organisation (Option C)."""
    token = tokens_de_connexion.get("superadmin")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def entetes_admin(tokens_de_connexion):
    """Fournit les en-têtes d'authentification pour l'utilisateur admin avec le contexte de l'organisation (Option C)."""
    token = tokens_de_connexion.get("admin")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def formateur_headers(tokens_de_connexion):
    """Fournit les en-têtes d'authentification pour l'utilisateur formateur avec le contexte de l'organisation (Option C)."""
    token = tokens_de_connexion.get("formateur")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def entetes_forme(tokens_de_connexion):
    """Fournit les en-têtes d'authentification pour l'utilisateur student avec le contexte de l'organisation (Option C)."""
    token = tokens_de_connexion.get("student")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


# ============================================================================
# FIXTURES DE CLIENT AUTHENTIFIÉ
# ============================================================================

@pytest.fixture
def client_authentifie(client, entetes_admin):
    """Retourne le client de test avec les en-têtes d'authentification admin pré-appliqués."""
    client.headers.update(entetes_admin)
    return client


@pytest.fixture
def client_superadmin_authentifie(client, entetes_superadmin):
    """Retourne le client de test avec les en-têtes d'authentification superadmin pré-appliqués."""
    client.headers.update(entetes_superadmin)
    return client


# ============================================================================
# FIXTURES DE FACTORY (Nettoyage automatique via suivi_documents)
# ============================================================================

@pytest.fixture
def fabrique_utilisateur_en_base(mongo_access, suivi_documents):
    """Factory pour créer des utilisateurs de test dans MongoDB, nettoyés automatiquement après le test."""
    def _creer_utilisateur_de_test(email=None, roles=None, password="TestPassword123!", matricule=None, **kwargs):  # pragma: allowlist secret
        email = email or f"testuser.{ObjectId()}@test.com"
        roles = roles or ["Formé"]
        matricule = matricule or f"TEST-{ObjectId()}"

        user_data = {
            "email": email,
            "nom": "Test",
            "prenom": "User",
            "hashed_password": hacher_mot_de_passe(password),
            "is_active": True,
            "is_configured": True,
            "roles": roles,
            "matricule": matricule,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.utilisateurs_collection.insert_one(user_data)
        suivi_documents.suivre_document("utilisateurs", result.inserted_id)  # Enable auto-nettoyer_documents_suivis!

        # Renvoie le document inséré avec ObjectId tel quel (le client sérialise si nécessaire)
        return mongo_access.utilisateurs_collection.find_one({"_id": result.inserted_id})

    return _creer_utilisateur_de_test


@pytest.fixture
def fabrique_groupe_en_base(mongo_access, suivi_documents):
    """Factory pour créer des groupes de test dans MongoDB, nettoyés automatiquement après le test."""
    def _creer_groupe_de_test(name=None, organism_id=None, **kwargs):
        name = name or f"test-group-{ObjectId()}"
        organism_id = organism_id or ID_ORG_TEST

        group_data = {
            "name": name,
            "organism_id": organism_id,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.groupe_collection.insert_one(group_data)
        suivi_documents.suivre_document("groupe", result.inserted_id)  # Nettoyage automatique activé

        # Renvoie le document inséré avec ObjectId tel quel
        return mongo_access.groupe_collection.find_one({"_id": result.inserted_id})

    return _creer_groupe_de_test


@pytest.fixture
def fabrique_session_en_base(mongo_access, suivi_documents):
    """Factory pour créer des sessions de test dans MongoDB, nettoyées automatiquement après le test."""
    def _creer_session_de_test(session_name=None, organization_id=None, **kwargs):
        session_name = session_name or f"test-session-{ObjectId()}"
        organization_id = organization_id or str(ID_ORG_TEST)

        session_data = {
            "session_name": session_name,
            "organization_id": organization_id,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.sessions_collection.insert_one(session_data)
        suivi_documents.suivre_document("sessions", result.inserted_id)  # Nettoyage automatique activé ! (utiliser 'sessions' et non 'session')

        # Renvoie le document inséré avec ObjectId tel quel
        return mongo_access.sessions_collection.find_one({"_id": result.inserted_id})

    return _creer_session_de_test
