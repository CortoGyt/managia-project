"""
Couche service pour les opérations CRUD sur les organismes.
Gère la logique métier et la validation pour la gestion des organismes.
"""


from app.core.exceptions import ResourceNotFoundException
from app.core.logger import get_logger
from app.crud.facture_crud import FactureCRUD
from app.crud.organismes_crud import OrganismeCRUD, champs_legaux_a_effacer
from app.crud.users_crud import UserCRUD
from app.models.admin_assignment_model import AdminAssignmentCreate, AdminAssignmentLink
from app.models.infos_legales_model import CHAMPS_INFOS_LEGALES
from app.models.organismes_model import OrganismeCreate, OrganismeUpdate
from app.models.users_model import UserCreate
from app.services.base import ServiceBase
from app.services.preferences_service import preferences_service
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = get_logger(__name__)


class OrganismeService(ServiceBase):
    """Service de gestion des organismes, avec logique métier et validation."""

    def __init__(self):
        super().__init__()
        self.crud = OrganismeCRUD()
        self.users_crud = UserCRUD()
        self.facture_crud = FactureCRUD()

    @staticmethod
    def _erreur_org_code_en_doublon(org_code) -> HTTPException:
        """409 commun à la création et à la modification : le code d'organisme est déjà pris."""
        logger.warning(f"Tentative de code d'organisme en doublon : {org_code}")
        return HTTPException(
            status_code=409,
            detail=f"Le code d'organisation '{org_code}' est déjà utilisé, veuillez en choisir un autre.",
        )

    def _verifier_org_code_disponible(self, org_code, exclure_id: str | None = None) -> None:
        """
        Refuse (409) un org_code déjà porté par un autre organisme.

        L'index unique_org_code protège aussi, mais seulement s'il existe en base : ce contrôle donne le même
        résultat sans lui, avec un message lisible. L'index reste le filet contre deux requêtes simultanées.
        """
        if org_code is not None and self.crud.org_code_existe(org_code, exclure_id):
            raise self._erreur_org_code_en_doublon(org_code)

    def creer_organisme(self, org_data: dict) -> dict:
        """
        Crée un nouvel organisme en base, sans préférences ni administrateur (voir creer_organisme_complet).

        Args:
            org_data: Dict des champs de l'organisme (nom, adresse, ville, code_postal, contact)

        Returns:
            dict: Organisme créé avec _id

        Raises:
            ValueError: Si la validation échoue
            HTTPException: Si l'opération en base échoue
        """
        try:
            self._verifier_org_code_disponible(org_data.get("org_code"))
            return self.crud.creer_organisme(org_data)
        except HTTPException:
            raise
        except DuplicateKeyError:
            raise self._erreur_org_code_en_doublon(org_data.get("org_code"))
        except PyMongoError:
            logger.exception("Erreur lors de la création de l'organisme")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    async def creer_organisme_complet(self, org_create: OrganismeCreate) -> dict:
        """
        Crée un organisme avec ses préférences par défaut et l'assignation d'admin demandée.

        L'assignation d'admin est validée avant toute écriture. Si une étape échoue après la création
        de l'organisme, la création est annulée (organisme puis préférences) et l'erreur d'origine remonte.
        L'envoi du mail d'activation reste à la charge de l'appelant.

        Args:
            org_create: Données de l'organisme, avec admin_assignment optionnel (link_existing, create_new, none)

        Returns:
            dict: Organisme créé, avec les liens d'administrateur

        Raises:
            ValueError: Si l'assignation d'admin est invalide
            HTTPException: Si une opération échoue (409 sur code d'organisme en doublon, 500 sur erreur de base)
        """
        # Valide l'assignation d'admin avant de créer l'organisme, pour éviter une création partielle.
        admin_assignment = org_create.admin_assignment
        if isinstance(admin_assignment, AdminAssignmentCreate):
            admin_assignment.valider_force_mot_de_passe()
            try:
                self.users_crud.obtenir_utilisateur_par_email(admin_assignment.email)
                raise ValueError("Un compte avec cet email d'administrateur existe déjà")
            except ResourceNotFoundException:
                pass

        elif isinstance(admin_assignment, AdminAssignmentLink):
            candidate_admin = self.users_crud.obtenir_utilisateur(admin_assignment.admin_user_id)
            if not candidate_admin:
                raise ValueError(f"Administrateur introuvable : {admin_assignment.admin_user_id}")

            candidate_roles = candidate_admin.get("roles", [])
            has_admin_role = "Admin" in candidate_roles or "SuperAdmin" in candidate_roles
            if not has_admin_role:
                raise ValueError(
                    f"L'utilisateur {admin_assignment.admin_user_id} n'a pas le rôle Admin ou SuperAdmin"
                )

        # Extrait les données de l'organisme (hors admin_assignment)
        org_data = {
            "nom": org_create.nom,
            "adresse": org_create.adresse,
            "ville": org_create.ville,
            "code_postal": org_create.code_postal,
            "contact": org_create.contact,
            "org_code": org_create.org_code
        }

        # Copie les champs infos légales du modèle de requête si présents et non None
        for champ in CHAMPS_INFOS_LEGALES:
            valeur = getattr(org_create, champ, None)
            if valeur is not None:
                org_data[champ] = valeur

        result = self.creer_organisme(org_data)
        org_id = result.get("_id")

        try:
            # Crée les préférences par défaut pour le nouvel organisme
            try:
                await preferences_service.creer_preferences_par_defaut(org_id)
                logger.info(f"Préférences par défaut créées pour l'organisme {org_id}")
            except HTTPException:
                #journalise mais n'échoue pas la création de l'organisme si les préférences échouent
                logger.warning(f"Échec de la création des préférences par défaut pour l'organisme {org_id}")

            if isinstance(admin_assignment, AdminAssignmentLink):
                result = self._lier_admin_existant(org_id, admin_assignment.admin_user_id)
                logger.info(f"Organisme {org_id} créé avec l'administrateur lié {admin_assignment.admin_user_id}")

            elif isinstance(admin_assignment, AdminAssignmentCreate):
                result = self._creer_et_lier_nouvel_admin(org_id, admin_assignment)
                logger.info(f"Organisme {org_id} créé avec le nouvel administrateur {admin_assignment.email}")

            return result
        except (ValueError, HTTPException, PyMongoError):
            # Échec après la création de l'organisme : on annule, puis l'erreur d'origine remonte
            await self._annuler_creation_organisme(org_id)
            raise

    async def _annuler_creation_organisme(self, org_id: str):
        """Annule une création d'organisme restée à moitié faite : supprime l'organisme, puis ses préférences par défaut.

        Chaque étape est tentée même si la précédente échoue ; un échec d'annulation est journalisé
        sans masquer l'erreur d'origine.
        """
        try:
            self.supprimer_organisme(org_id)
            logger.warning(f"Organisme {org_id} annulé après l'échec de sa création")
        except (HTTPException, PyMongoError):
            logger.error(f"Échec de l'annulation pour l'organisme {org_id}")

        try:
            await preferences_service.supprimer_preferences_organisme(org_id)
            logger.warning(f"Préférences annulées pour l'organisme {org_id}")
        except PyMongoError:
            logger.error(f"Échec de l'annulation des préférences pour l'organisme {org_id}")

    def obtenir_organisme(self, org_id: str) -> dict | None:
        """
        Récupère un organisme par son ID.

        Args:
            org_id: ObjectId sous forme de chaîne

        Returns:
            dict: Données de l'organisme, ou None si introuvable
        """
        try:
            return self.crud.obtenir_organisme(org_id)
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la récupération de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def lister_organismes(self) -> list[dict]:
        """
        Liste tous les organismes.

        Returns:
            List[dict]: Tous les organismes
        """
        try:
            return self.crud.lister_organismes()
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception("Erreur lors du listage des organismes")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def mettre_a_jour_organisme(self, org_id: str, update_data: OrganismeUpdate) -> dict | None:
        """
        Met à jour un organisme par son ID.

        Args:
            org_id: ObjectId sous forme de chaîne
            update_data: Champs à mettre à jour

        Returns:
            dict: Organisme mis à jour, ou None si introuvable
        """
        try:
            # Retire les valeurs None pour ne mettre à jour que les champs fournis
            update_dict = {}
            for k, v in update_data.model_dump().items():
                if v is not None:
                    update_dict[k] = v

            if not update_dict and not champs_legaux_a_effacer(update_data):
                return self.obtenir_organisme(org_id)

            self._verifier_org_code_disponible(update_dict.get("org_code"), exclure_id=org_id)
            return self.crud.mettre_a_jour_organisme(org_id, update_data)
        except HTTPException:
            raise
        except DuplicateKeyError:
            raise self._erreur_org_code_en_doublon(update_data.org_code)
        except PyMongoError:
            logger.exception(f"Erreur lors de la mise à jour de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def supprimer_organisme(self, org_id: str) -> dict:
        """
        Supprime un organisme par son ID.

        Args:
            org_id: ObjectId sous forme de chaîne

        Returns:
            dict: Résultat avec deleted_count

        Raises:
            HTTPException: 409 si des factures référencent l'organisme. MongoDB ne vérifie pas
                les références : sans ce contrôle, une facture pourrait pointer vers un organisme
                supprimé. Les factures émises sont conservées, leur organisme aussi.
            HTTPException: 409 si l'organisme contient encore des utilisateurs (hors comptes Admin),
                des groupes ou des sessions : ils resteraient en base avec un organism_id orphelin.
        """
        try:
            references = self.facture_crud.compter_par_organisme(str(org_id).lower())
            if references["emises"] > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Suppression impossible : cet organisme est référencé par {references['emises']} "
                        "facture(s) émise(s), qui doivent être conservées."
                    ),
                )
            if references["brouillons"] > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Suppression impossible : cet organisme est référencé par {references['brouillons']} "
                        "brouillon(s) de facture. Supprimez-les d'abord."
                    ),
                )
            dependances = self.crud.compter_dependances(str(org_id))
            restes = []
            if dependances["utilisateurs"] > 0:
                restes.append(f"{dependances['utilisateurs']} utilisateur(s)")
            if dependances["groupes"] > 0:
                restes.append(f"{dependances['groupes']} groupe(s)")
            if dependances["sessions"] > 0:
                restes.append(f"{dependances['sessions']} session(s)")
            if dependances.get("templates", 0) > 0:
                restes.append(f"{dependances['templates']} template(s) de session")
            if restes:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Suppression impossible : cet organisme contient encore {', '.join(restes)}. "
                        "Supprimez-les d'abord."
                    ),
                )
            return self.crud.supprimer_organisme(org_id)
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la suppression de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def _lier_admin_existant(self, org_id: str, admin_user_id: str) -> dict:
        """
        Lie un administrateur existant à un organisme.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_user_id: ObjectId de l'administrateur sous forme de chaîne

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si l'utilisateur n'existe pas ou n'a pas le rôle admin
            Exception: Si l'opération en base échoue
        """
        try:
            # Vérifie que l'utilisateur existe et a le rôle Admin
            user = self.users_crud.obtenir_utilisateur(admin_user_id)
            if not user:
                raise ValueError(f"Administrateur introuvable : {admin_user_id}")

            if "Admin" not in user.get("roles", []) and "SuperAdmin" not in user.get("roles", []):
                raise ValueError(f"L'utilisateur {admin_user_id} n'a pas le rôle Admin ou SuperAdmin")

            # Récupère l'organisme actuel
            org = self.obtenir_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            # Inscrit l'organisme sur le compte : ce sont ses droits réels (le SuperAdmin reste sans organisme)
            est_superadmin = "SuperAdmin" in user.get("roles", [])
            if not est_superadmin and not self.users_crud.rattacher_a_organisme(admin_user_id, org_id):
                raise ValueError(f"L'administrateur {admin_user_id} est déjà rattaché à un autre organisme")

            # Ajoute l'administrateur en une écriture atomique (sans doublon)
            result = self.crud.ajouter_admin(org_id, admin_user_id)
            logger.info(f"Administrateur {admin_user_id} lié à l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la liaison de l'administrateur {admin_user_id} à l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def _creer_et_lier_nouvel_admin(self, org_id: str, admin_data: AdminAssignmentCreate) -> dict:
        """
        Crée un nouvel administrateur et le lie à un organisme.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_data: Données de création de l'administrateur (email, password, prenom, nom)

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si la validation échoue
            Exception: Si l'opération en base échoue
        """
        try:
            # Crée l'utilisateur avec le rôle Admin
            # AdminAssignmentCreate garantit désormais que prenom et nom existent
            user_create = UserCreate(
                email=admin_data.email,
                prenom=admin_data.prenom,
                nom=admin_data.nom,
                roles=["Admin"],
                organism_id=org_id,
                password=admin_data.password
            )

            # Crée l'utilisateur
            created_user = self.users_crud.creer_utilisateur(user_create)
            new_admin_id = str(created_user.get("_id"))

            logger.info(f"Nouvel administrateur créé : {new_admin_id} pour l'email {admin_data.email}")

            try:
                # Lie à l'organisme
                org = self.obtenir_organisme(org_id)
                if not org:
                    raise ValueError(f"Organisme introuvable : {org_id}")

                # Ajoute l'administrateur en une écriture atomique
                result = self.crud.ajouter_admin(org_id, new_admin_id)
                logger.info(f"Nouvel administrateur {new_admin_id} lié à l'organisme {org_id}")
                return result
            except (ValueError, HTTPException, PyMongoError):
                # La liaison a échoué alors que le compte vient d'être créé : on le retire, sinon il resterait
                # sans organisme et son e-mail bloquerait une nouvelle tentative
                try:
                    self.users_crud.supprimer_utilisateur(new_admin_id)
                    logger.warning(f"Compte administrateur {new_admin_id} annulé : liaison à l'organisme {org_id} impossible")
                except (HTTPException, PyMongoError):
                    logger.error(f"Échec de l'annulation du compte administrateur {new_admin_id}")
                raise

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la création et de la liaison de l'administrateur à l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def _verifier_protection_dernier_admin(self, org_id: str, admin_id_to_remove: str) -> bool:
        """
        Vérifie si retirer cet administrateur laisserait l'organisme sans aucun administrateur.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_id_to_remove: ID de l'administrateur dont on vérifie le retrait

        Returns:
            bool: True si le retrait est autorisé, False s'il violerait la règle du dernier administrateur

        Raises:
            Exception: Si l'opération en base échoue
        """
        try:
            org = self.obtenir_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []

            # S'il n'y a qu'un seul administrateur et qu'on tente de le retirer, on bloque
            if len(admin_ids) == 1 and admin_ids[0] == admin_id_to_remove:
                logger.warning(f"Tentative de retrait du dernier administrateur {admin_id_to_remove} de l'organisme {org_id}")
                return False

            return True

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la vérification de la protection admin pour l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def ajouter_admin_a_organisme(self, org_id: str, admin_user_id: str) -> dict:
        """
        Ajoute un administrateur existant à un organisme (après création).

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_user_id: ObjectId de l'administrateur sous forme de chaîne

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si l'utilisateur n'existe pas ou si la validation échoue
            Exception: Si l'opération en base échoue
        """
        try:
            return self._lier_admin_existant(org_id, admin_user_id)
        except HTTPException:
            raise
        except (ValueError, PyMongoError) as e:
            if isinstance(e, ValueError):
                raise
            logger.exception("Erreur lors de l'ajout de l'administrateur à l'organisme")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def retirer_admin_de_organisme(self, org_id: str, admin_user_id: str, effacer_organisme_du_compte: bool = True) -> dict:
        """
        Retire un administrateur d'un organisme, avec protection du dernier administrateur.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_user_id: ObjectId de l'administrateur sous forme de chaîne
            effacer_organisme_du_compte: True pour le bouton « Retirer » (le compte perd l'organisme) ;
                False quand le compte reste dans l'organisme sous un autre rôle, ou va être supprimé

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si le retrait violerait la règle du dernier administrateur
            Exception: Si l'opération en base échoue
        """
        try:
            # Vérifie la protection du dernier administrateur
            if not self._verifier_protection_dernier_admin(org_id, admin_user_id):
                raise ValueError("Impossible de retirer le dernier administrateur de l'organisme")

            org = self.obtenir_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            if admin_user_id not in admin_ids:
                raise ValueError(f"L'administrateur {admin_user_id} n'est pas lié à l'organisme {org_id}")

            # Retrait atomique : refusé en base si c'est le dernier administrateur
            result = self.crud.retirer_admin(org_id, admin_user_id)
            if result is None:
                raise ValueError(
                    f"Impossible de retirer l'administrateur {admin_user_id} : "
                    "il n'est plus lié à l'organisme ou c'en est le dernier"
                )
            # Efface l'organisme du compte : l'administrateur perd ses droits et redevient non affecté
            if effacer_organisme_du_compte:
                self.users_crud.detacher_de_organisme(admin_user_id, org_id)
            logger.info(f"Administrateur {admin_user_id} retiré de l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors du retrait de l'administrateur de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def transferer_admin_principal(self, org_id: str, new_primary_admin_id: str) -> dict:
        """
        Transfère le rôle d'administrateur principal à un autre administrateur.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            new_primary_admin_id: ObjectId de l'administrateur sous forme de chaîne

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si le nouvel administrateur principal n'est pas lié à l'organisme
            Exception: Si l'opération en base échoue
        """
        try:
            org = self.obtenir_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            if new_primary_admin_id not in admin_ids:
                raise ValueError(f"L'administrateur {new_primary_admin_id} n'est pas lié à l'organisme {org_id}")

            # Met à jour l'administrateur principal
            update_data = OrganismeUpdate(primary_admin_id=new_primary_admin_id)
            result = self.mettre_a_jour_organisme(org_id, update_data)
            logger.info(f"Administrateur principal transféré à {new_primary_admin_id} pour l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors du transfert de l'administrateur principal pour l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def obtenir_admins_organisme(self, org_id: str) -> list[dict]:
        try:
            org = self.obtenir_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            admins = []

            for admin_id in admin_ids:
                try:
                    admin = self.users_crud.obtenir_utilisateur(admin_id)
                    if admin:
                        admin.pop("hashed_password", None)
                        admin["is_primary"] = admin_id == org.get("primary_admin_id")
                        admins.append(admin)
                except (PyMongoError, HTTPException):
                    raise
                except (TypeError, AttributeError, KeyError) as e:
                    logger.warning(f"Échec de la récupération de l'administrateur {admin_id} : {e}")
                    continue

            return admins
        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la récupération des administrateurs de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail="Erreur de base de données")

    def lister_admins_eligibles(self) -> list[dict]:
        try:
            all_users = self.users_crud.obtenir_tous_les_utilisateurs()
            eligible = []

            for user in all_users:
                if "Admin" in user.get("roles", []) or "SuperAdmin" in user.get("roles", []):
                    user.pop("hashed_password", None)
                    eligible.append(user)

            return eligible
        except HTTPException:
            raise
        except PyMongoError:
            logger.exception("Erreur lors de la récupération des administrateurs éligibles")
            raise HTTPException(status_code=500, detail="Erreur de base de données")


# Instance singleton
organisme_service = OrganismeService()
