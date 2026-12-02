import datetime

from app.core.error_handler import journaliser_erreur_base_de_donnees
from app.core.exceptions import (
    AuthenticationException,
    DatabaseException,
    DuplicateResourceException,
    ResourceNotFoundException,
)
from app.core.logger import get_logger
from app.core.security import verifier_mot_de_passe
from app.crud.base_crud import BaseCRUD
from app.models.users_model import DEFAULT_ROLE, UserCreate, UserInDB, UserUpdate
from app.utils.counter_utils import generer_matricule
from app.utils.id_utils import vers_object_id
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = get_logger(__name__)

# Délai croissant après des échecs de connexion : à partir du 5e échec, 30 s puis le double à chaque échec, 15 min au plus
ECHECS_AVANT_DELAI = 5
DELAI_INITIAL_SECONDES = 30
DELAI_MAXIMUM_SECONDES = 900

class UserCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.utilisateurs_collection

    def creer_utilisateur(self, user_data: UserCreate):
        """Crée un utilisateur avec un email normalisé en minuscules et des ID au format ObjectId."""
        normalized_email = user_data.email.lower()

        if self.db.find_one({"email": normalized_email}):
            journaliser_erreur_base_de_donnees("insert", "users_db", error="duplicate_email")
            raise DuplicateResourceException(
                "Email",
                log_details=f"Attempted to create user with existing email: {normalized_email}"
            )

        user_data_dict = user_data.model_dump()
        user_data_dict.pop('password', None)

        # Normalise les données
        user_data_dict["email"] = normalized_email
        user_data_dict["hashed_password"] = "PENDING"
        user_data_dict["is_active"] = False
        user_data_dict["created_at"] = datetime.datetime.now(datetime.timezone.utc)

        if "roles" not in user_data_dict or not user_data_dict["roles"]:
            user_data_dict["roles"] = [DEFAULT_ROLE]

        # Convertit les ID chaîne en ObjectId pour le stockage MongoDB (option C)
        if user_data_dict.get("organism_id"):
            user_data_dict["organism_id"] = vers_object_id(user_data_dict["organism_id"])
        if user_data_dict.get("group_id"):
            user_data_dict["group_id"] = vers_object_id(user_data_dict["group_id"])

        # Génère le matricule à partir de org_code et des initiales de l'utilisateur
        if not user_data_dict.get("organism_id"):
            # Cas SuperAdmin : aucun organisme (None ou chaîne vide)
            org_code = "SYSADMIN"
        else:
            # Récupère l'organisme pour obtenir org_code
            organism_id = user_data_dict["organism_id"]
            organisme_col = self.mongo_access.db["organismes_db"]
            organisme_doc = organisme_col.find_one({"_id": organism_id})

            if not organisme_doc:
                journaliser_erreur_base_de_donnees("lookup", "organismes_db", error="organisme_not_found")
                raise ResourceNotFoundException(
                    "Organisme",
                    log_details=f"Organisme introuvable pour l'ID : {organism_id}"
                )

            org_code = organisme_doc.get("org_code")
            if not org_code:
                journaliser_erreur_base_de_donnees("lookup", "organismes_db", error="org_code_missing")
                raise ValueError(f"L'organisme {organism_id} n'a pas de org_code")

        # Génère le matricule (utilise un compteur atomique pour le numéro de séquence)
        prenom = user_data_dict.get("prenom", "")
        nom = user_data_dict.get("nom", "")
        matricule = generer_matricule(org_code, prenom, nom)
        user_data_dict["matricule"] = matricule
        logger.info(f"Matricule {matricule} généré pour l'utilisateur {normalized_email} de l'organisme {org_code}")

        try:
            result = self.db.insert_one(user_data_dict)
            user_data_dict["_id"] = result.inserted_id
            return user_data_dict
        except DuplicateKeyError as e:
            # Capture un matricule en doublon (violation de l'index unique sur le champ matricule)
            journaliser_erreur_base_de_donnees("insert", "users_db", error="duplicate_matricule")
            raise DuplicateResourceException(
                "Matricule",
                log_details=f"Matricule {matricule} en doublon lors de la création de l'utilisateur pour l'email {normalized_email} : {e!s}"
            )
        except PyMongoError as e:
            journaliser_erreur_base_de_donnees("insert", "users_db", error=str(type(e).__name__))
            raise DatabaseException(
                "Échec de la création de l'utilisateur",
                log_details=f"Erreur lors de la création de l'utilisateur : {e!s}"
            )

    def authentifier_utilisateur(self, username: str, password: str):
        """Authentifie l'utilisateur avec une recherche d'email insensible à la casse."""
        normalized_email = username.lower()
        user = self.db.find_one({"email": normalized_email})

        if not user:
            logger.warning(f"Échec de connexion : utilisateur {normalized_email} introuvable")
            return None

        if user.get('hashed_password') == "PENDING":
            logger.warning(f"Échec de connexion : mot de passe en attente pour l'utilisateur {normalized_email}")
            return None

        maintenant = datetime.datetime.now(datetime.timezone.utc)
        verrouille_jusqu = user.get("locked_until")
        if verrouille_jusqu is not None:
            if verrouille_jusqu.tzinfo is None:
                verrouille_jusqu = verrouille_jusqu.replace(tzinfo=datetime.timezone.utc)
            if verrouille_jusqu > maintenant:
                secondes = int((verrouille_jusqu - maintenant).total_seconds()) + 1
                logger.warning(f"Connexion refusée : délai en cours après des échecs pour {normalized_email}")
                raise AuthenticationException(
                    message=f"Trop de tentatives de connexion. Réessayez dans {secondes} seconde(s).",
                    log_details=f"Connexion refusée (délai après échecs) pour l'utilisateur : {normalized_email}"
                )

        if not verifier_mot_de_passe(password, user['hashed_password']):
            logger.warning(f"Échec de connexion : mot de passe invalide pour {normalized_email}")
            echecs = self.db.find_one_and_update(
                {"_id": user["_id"]},
                {"$inc": {"failed_logins": 1}},
                return_document=ReturnDocument.AFTER
            )["failed_logins"]
            if echecs >= ECHECS_AVANT_DELAI:
                delai = min(DELAI_INITIAL_SECONDES * 2 ** (echecs - ECHECS_AVANT_DELAI), DELAI_MAXIMUM_SECONDES)
                self.db.update_one(
                    {"_id": user["_id"]},
                    {"$set": {"locked_until": maintenant + datetime.timedelta(seconds=delai)}}
                )
            return None

        if user.get("failed_logins"):
            self.db.update_one({"_id": user["_id"]}, {"$unset": {"failed_logins": "", "locked_until": ""}})

        # Convertit les types BSON pour la compatibilité Pydantic
        user["_id"] = str(user["_id"])
        for field in ["organism_id", "group_id"]:
            if user.get(field):
                user[field] = str(user[field])

        return UserInDB(**user)

    def obtenir_utilisateur_par_email(self, email: str):
        """Récupère l'utilisateur avec une recherche insensible à la casse."""
        normalized_email = email.lower()
        user = self.db.find_one({'email': normalized_email})
        if user is None:
            raise ResourceNotFoundException(
                "User",
                log_details=f"Utilisateur introuvable par email : {normalized_email}"
            )
        return self._serialiser(user)

    def mettre_a_jour_utilisateur(self, email: str, user: UserUpdate) -> dict:
        """Met à jour l'utilisateur en s'assurant que l'email reste en minuscules s'il est modifié."""
        normalized_old_email = email.lower()
        original_data = user.model_dump(exclude_unset=True)
        update_data = {}

        if "email" in original_data:
            new_email = original_data["email"].lower()
            if not new_email:
                raise HTTPException(status_code=400, detail="L'email ne peut pas être vide")
            update_data["email"] = new_email

        if "roles" in original_data:
            update_data["roles"] = original_data["roles"] or [DEFAULT_ROLE]

        if "is_active" in original_data:
            update_data["is_active"] = original_data["is_active"]

        if update_data:
            self.db.update_one({"email": normalized_old_email}, {"$set": update_data})
        else:
            raise HTTPException(status_code=400, detail="Aucun champ valide fourni")

        search_email = update_data.get("email", normalized_old_email)
        return self.db.find_one({"email": search_email})

    def desactiver_utilisateur(self, email: str):
        self.db.update_one({"email": email.lower()}, {"$set": {"is_active": False}})

    def obtenir_utilisateur(self, user_id: str) -> dict:
        return self._serialiser(self._obtenir_par_id(user_id))

    def obtenir_tous_les_utilisateurs(self):
        return self._serialiser_liste(self._lister())

    def obtenir_utilisateurs_par_organisme(self, organism_id) -> list[dict]:
        """
        Récupère tous les utilisateurs d'un organisme donné.

        Args:
            organism_id: ObjectId ou ID chaîne de l'organisme

        Returns:
            Liste de documents utilisateur avec les champs _id, email, organism_id
        """

        # Tente de convertir en ObjectId au cas où il serait stocké ainsi
        try:
            org_query_id = ObjectId(organism_id)
        except (ValueError, InvalidId):
            org_query_id = organism_id

        # Interroge avec les variantes ObjectId et chaîne pour plus de flexibilité
        users = self.db.find(
            {"organism_id": {"$in": [org_query_id, str(org_query_id)]}},
            {"_id": 1, "email": 1, "organism_id": 1}
        )
        return self._serialiser_liste(list(users))

    def rattacher_a_organisme(self, user_id: str, org_id: str) -> bool:
        """Inscrit l'organisme sur le compte s'il n'en a pas, ou déjà celui-ci ; renvoie False s'il en a un autre."""
        oid_organisme = self._vers_object_id(org_id)
        resultat = self.db.update_one(
            {"_id": self._vers_object_id(user_id), "organism_id": {"$in": [None, "", oid_organisme, org_id]}},
            {"$set": {"organism_id": oid_organisme}},
        )
        return resultat.matched_count == 1

    def detacher_de_organisme(self, user_id: str, org_id: str) -> None:
        """Efface l'organisme du compte, seulement si c'est bien celui-ci."""
        oid_organisme = self._vers_object_id(org_id)
        self.db.update_one(
            {"_id": self._vers_object_id(user_id), "organism_id": {"$in": [oid_organisme, org_id]}},
            {"$unset": {"organism_id": ""}},
        )

    def supprimer_utilisateur(self, user_id: str) -> bool:
        deleted = self._supprimer(user_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        return True
