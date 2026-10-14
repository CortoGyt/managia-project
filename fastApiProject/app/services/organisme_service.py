"""
Couche service pour les opérations CRUD sur les organismes.
Gère la logique métier et la validation pour la gestion des organismes.
"""


from app.core.logger import get_logger
from app.crud.facture_crud import FactureCRUD
from app.crud.organismes_crud import OrganismeCRUD
from app.crud.users_crud import UserCRUD
from app.models.admin_assignment_model import AdminAssignmentCreate
from app.models.organismes_model import OrganismeUpdate
from app.models.users_model import UserCreate
from app.services.base import ServiceBase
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

    def create_organisme(self, org_data: dict) -> dict:
        """
        Crée un nouvel organisme et initialise ses préférences par défaut.

        Args:
            org_data: Dict des champs de l'organisme (nom, adresse, ville, code_postal, contact)

        Returns:
            dict: Organisme créé avec _id

        Raises:
            ValueError: Si la validation échoue
            HTTPException: Si l'opération en base échoue
        """
        try:
            # Crée l'organisme en base
            result = self.crud.create_organisme(org_data)

            # Crée automatiquement les préférences par défaut du nouvel organisme
            try:
                org_id = result.get("_id")
                if org_id:
                    # Note : la création asynchrone des préférences est gérée au niveau de l'endpoint
                    logger.debug(f"Organisme créé : {org_id}, les préférences seront créées par l'endpoint")
            except (PyMongoError, HTTPException):
                raise
            except (TypeError, AttributeError, KeyError) as e:
                logger.warning(f"Erreur lors du traitement de la création de l'organisme {result.get('_id')} : {e}")

            return result
        except HTTPException:
            raise
        except DuplicateKeyError:
            logger.warning(f"Tentative de code d'organisme en doublon : {org_data.get('org_code')}")
            raise HTTPException(
                status_code=409,
                detail=f"Le code d'organisation '{org_data.get('org_code')}' est déjà utilisé, veuillez en choisir un autre."
            )
        except PyMongoError as e:
            logger.exception("Erreur lors de la création de l'organisme")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def get_organisme(self, org_id: str) -> dict | None:
        """
        Récupère un organisme par son ID.

        Args:
            org_id: ObjectId sous forme de chaîne

        Returns:
            dict: Données de l'organisme, ou None si introuvable
        """
        try:
            return self.crud.get_organisme(org_id)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la récupération de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def list_organismes(self) -> list[dict]:
        """
        Liste tous les organismes.

        Returns:
            List[dict]: Tous les organismes
        """
        try:
            return self.crud.list_organismes()
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception("Erreur lors du listage des organismes")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def update_organisme(self, org_id: str, update_data: OrganismeUpdate) -> dict | None:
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

            if not update_dict:
                return self.get_organisme(org_id)

            return self.crud.update_organisme(org_id, update_data)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la mise à jour de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def delete_organisme(self, org_id: str) -> dict:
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
            if restes:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Suppression impossible : cet organisme contient encore {', '.join(restes)}. "
                        "Supprimez-les d'abord."
                    ),
                )
            return self.crud.delete_organisme(org_id)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la suppression de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def search_organismes(self, query: str) -> list[dict]:
        """
        Recherche des organismes par nom ou ville.

        Args:
            query: Chaîne de recherche

        Returns:
            List[dict]: Organismes correspondants
        """
        try:
            return self.crud.search_organismes(query)
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception("Erreur lors de la recherche d'organismes")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def _link_existing_admin(self, org_id: str, admin_user_id: str) -> dict:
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
            user = self.users_crud.get_user(admin_user_id)
            if not user:
                raise ValueError(f"Administrateur introuvable : {admin_user_id}")

            if "Admin" not in user.get("roles", []) and "SuperAdmin" not in user.get("roles", []):
                raise ValueError(f"L'utilisateur {admin_user_id} n'a pas le rôle Admin ou SuperAdmin")

            # Récupère l'organisme actuel
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            # Ajoute admin_id s'il n'est pas déjà présent
            admin_ids = org.get("admin_ids", []) or []
            if admin_user_id not in admin_ids:
                admin_ids.append(admin_user_id)

            # Défini comme principal si c'est le premier administrateur
            primary_admin_id = org.get("primary_admin_id")
            if not primary_admin_id:
                primary_admin_id = admin_user_id

            # Met à jour l'organisme
            update_data = OrganismeUpdate(admin_ids=admin_ids, primary_admin_id=primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Administrateur {admin_user_id} lié à l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la liaison de l'administrateur {admin_user_id} à l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def _create_and_link_new_admin(self, org_id: str, admin_data: AdminAssignmentCreate) -> dict:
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
            created_user = self.users_crud.create_user(user_create)
            new_admin_id = str(created_user.get("_id"))

            logger.info(f"Nouvel administrateur créé : {new_admin_id} pour l'email {admin_data.email}")

            # Lie à l'organisme
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            # Ajoute admin_id
            admin_ids = org.get("admin_ids", []) or []
            admin_ids.append(new_admin_id)

            # Défini comme principal si c'est le premier administrateur
            primary_admin_id = org.get("primary_admin_id") or new_admin_id

            # Met à jour l'organisme
            update_data = OrganismeUpdate(admin_ids=admin_ids, primary_admin_id=primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Nouvel administrateur {new_admin_id} lié à l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la création et de la liaison de l'administrateur à l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def _validate_last_admin_protection(self, org_id: str, admin_id_to_remove: str) -> bool:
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
            org = self.get_organisme(org_id)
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
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la vérification de la protection admin pour l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def add_admin_to_org(self, org_id: str, admin_user_id: str) -> dict:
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
            return self._link_existing_admin(org_id, admin_user_id)
        except HTTPException:
            raise
        except (ValueError, PyMongoError) as e:
            if isinstance(e, ValueError):
                raise
            logger.exception("Erreur lors de l'ajout de l'administrateur à l'organisme")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def link_existing_admin(self, org_id: str, admin_user_id: str) -> dict:
        """
        API publique : lie un administrateur existant à un organisme.

        Voir _link_existing_admin() pour la documentation détaillée et la logique de validation.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_user_id: ObjectId de l'administrateur sous forme de chaîne

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si l'utilisateur n'existe pas ou n'a pas le rôle admin
            HTTPException: Si l'opération en base échoue
        """
        return self._link_existing_admin(org_id, admin_user_id)

    def remove_admin_from_org(self, org_id: str, admin_user_id: str) -> dict:
        """
        Retire un administrateur d'un organisme, avec protection du dernier administrateur.

        Args:
            org_id: ObjectId de l'organisme sous forme de chaîne
            admin_user_id: ObjectId de l'administrateur sous forme de chaîne

        Returns:
            dict: Organisme mis à jour

        Raises:
            ValueError: Si le retrait violerait la règle du dernier administrateur
            Exception: Si l'opération en base échoue
        """
        try:
            # Vérifie la protection du dernier administrateur
            if not self._validate_last_admin_protection(org_id, admin_user_id):
                raise ValueError("Impossible de retirer le dernier administrateur de l'organisme")

            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            if admin_user_id not in admin_ids:
                raise ValueError(f"L'administrateur {admin_user_id} n'est pas lié à l'organisme {org_id}")

            # Retire l'administrateur
            admin_ids.remove(admin_user_id)

            # Si l'administrateur principal est retiré, transfère au premier administrateur restant
            primary_admin_id = org.get("primary_admin_id")
            if primary_admin_id == admin_user_id and admin_ids:
                primary_admin_id = admin_ids[0]
            elif not admin_ids:
                primary_admin_id = None

            # Met à jour l'organisme
            update_data = OrganismeUpdate(admin_ids=admin_ids, primary_admin_id=primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Administrateur {admin_user_id} retiré de l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors du retrait de l'administrateur de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def transfer_primary_admin(self, org_id: str, new_primary_admin_id: str) -> dict:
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
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            if new_primary_admin_id not in admin_ids:
                raise ValueError(f"L'administrateur {new_primary_admin_id} n'est pas lié à l'organisme {org_id}")

            # Met à jour l'administrateur principal
            update_data = OrganismeUpdate(primary_admin_id=new_primary_admin_id)
            result = self.update_organisme(org_id, update_data)
            logger.info(f"Administrateur principal transféré à {new_primary_admin_id} pour l'organisme {org_id}")
            return result

        except ValueError:
            raise
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception(f"Erreur lors du transfert de l'administrateur principal pour l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def get_org_admins(self, org_id: str) -> list[dict]:
        try:
            org = self.get_organisme(org_id)
            if not org:
                raise ValueError(f"Organisme introuvable : {org_id}")

            admin_ids = org.get("admin_ids", []) or []
            admins = []

            for admin_id in admin_ids:
                try:
                    admin = self.users_crud.get_user(admin_id)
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
        except PyMongoError as e:
            logger.exception(f"Erreur lors de la récupération des administrateurs de l'organisme {org_id}")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")

    def list_eligible_admins(self) -> list[dict]:
        try:
            all_users = self.users_crud.get_all_users()
            eligible = []

            for user in all_users:
                if "Admin" in user.get("roles", []) or "SuperAdmin" in user.get("roles", []):
                    user.pop("hashed_password", None)
                    eligible.append(user)

            return eligible
        except HTTPException:
            raise
        except PyMongoError as e:
            logger.exception("Erreur lors de la récupération des administrateurs éligibles")
            raise HTTPException(status_code=500, detail=f"Erreur de base de données : {e}")


# Instance singleton
organisme_service = OrganismeService()
