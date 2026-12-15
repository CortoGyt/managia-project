from datetime import datetime, timezone

from app.core.logger import get_logger
from app.models.group_model import GroupCreate, GroupDisplay, GroupUpdate
from app.models.users_model import UserDisplay
from app.services.base import ServiceBase
from app.utils.groupes_utils import filtre_groupes_du_formateur
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

logger = get_logger(__name__)


class GroupService(ServiceBase):
    """
    Service de gestion des groupes, avec prise en charge des transactions.

    REFACTORISÉ : étend désormais ServiceBase pour un accès MongoDB cohérent.
    - Hérite de self.db et self.client de ServiceBase
    - Utilise self.client pour la prise en charge des transactions (self.client.start_session())
    """
    def __init__(self):
        super().__init__()
        # Références des collections définies via self.db (hérité de ServiceBase)
        self.groups_col = self.db.group_db
        self.users_col = self.db.users_db

    def _obtenir_requete_groupes_visibles(self, current_user: UserDisplay | None) -> dict:
        """
        Construit un filtre de requête MongoDB selon le rôle, pour la visibilité des groupes.

        Contrôle d'accès selon le rôle :
        - SuperAdmin : voit tous les groupes (aucun filtre)
        - Admin : ne voit que les groupes de son organism_id
        - Formé : ne voit que les groupes où il figure dans membres
        - Autre/Inconnu : accès refusé (ensemble de résultats vide)

        Args:
            current_user: objet UserDisplay avec roles, id, organism_id

        Returns:
            Dict de requête MongoDB (vide = sans restriction, requête précise = filtré)
        """
        if not current_user:
            logger.warning("[_obtenir_requete_groupes_visibles] Aucun current_user fourni, accès refusé")
            return {"_id": {"$exists": False}}

        roles = current_user.roles or []
        user_id = str(current_user.id) if current_user.id else None
        org_id = str(current_user.organism_id) if current_user.organism_id else None

        logger.debug(
            f"[_obtenir_requete_groupes_visibles] utilisateur={current_user.email}, rôles={roles}, "
            f"id={user_id}, organisme={org_id}"
        )

        if "SuperAdmin" in roles:
            logger.debug("  → SuperAdmin : aucun filtre (voit tous les groupes)")
            return {}

        if "Admin" in roles:
            logger.debug(f"  → Admin : filtre sur organism_id={org_id}")
            return {"organism_id": org_id}

        if "Formateur" in roles:
            logger.debug("  → Formateur : groupes dont il est membre ou liés à ses sessions")
            if not user_id:
                logger.warning("  → Formateur sans identifiant utilisateur, accès refusé")
                return {"_id": {"$exists": False}}
            return filtre_groupes_du_formateur(self.db.sessions_db, user_id)

        if "Formé" in roles:
            logger.debug("  → Formé : filtre sur l'appartenance au groupe (utilisateur dans la liste membres)")
            if not user_id:
                logger.warning("  → Formé sans identifiant utilisateur, accès refusé")
                return {"_id": {"$exists": False}}
            return {"membres": {"$in": [user_id]}}

        logger.warning(f"  → Rôles inconnus : {roles}, accès refusé (résultat vide)")
        return {"_id": {"$exists": False}}

    def _construire_requete_id_perimetre(self, obj_id: ObjectId, visibility_query: dict) -> dict:
        """
        Combine un _id de document précis avec un filtre de visibilité.
        Certains filtres de visibilité (le cas du Formateur ci-dessus) utilisent "_id" comme
        clé propre. Un {"_id": obj_id, **visibility_query} naïf laisserait cette clé
        écraser silencieusement l'id demandé au lieu de le restreindre. Quand les deux
        côtés utilisent "_id", on les combine avec $and plutôt que de fusionner le dict.
        """
        if "_id" in visibility_query:
            return {"$and": [{"_id": obj_id}, visibility_query]}
        combined = {"_id": obj_id}
        for key, value in visibility_query.items():
            combined[key] = value
        return combined

    @staticmethod
    def _meme_organisme(user: dict, organism_id) -> bool:
        """Vrai si l'utilisateur appartient à l'organisme donné (comparaison en chaînes)."""
        organisme_utilisateur = user.get("organism_id")
        if not organisme_utilisateur or not organism_id:
            return False
        return str(organisme_utilisateur) == str(organism_id)

    def _valider_membres(self, organism_id, user_ids: list[str]) -> list[str]:
        """
        Valide une liste complète de membres pour un groupe et la renvoie dédoublonnée.

        - chaque identifiant doit être un ObjectId valide (400 sinon)
        - chaque utilisateur doit exister ET appartenir à l'organisme du groupe (404 sinon,
          sans distinguer « inexistant » et « autre organisme » pour ne rien révéler)
        """
        uniques: list[str] = []
        for uid in user_ids:
            try:
                uid_str = str(ObjectId(uid))
            except (InvalidId, TypeError):
                raise HTTPException(status_code=400, detail=f"Identifiant d'utilisateur invalide : {uid}")
            if uid_str not in uniques:
                uniques.append(uid_str)
        if not uniques:
            return []

        ids_objets = []
        for uid in uniques:
            ids_objets.append(ObjectId(uid))
        trouves = {}
        for u in self.users_col.find({"_id": {"$in": ids_objets}}, {"organism_id": 1}):
            trouves[str(u["_id"])] = u
        refuses = []
        for uid in uniques:
            if uid not in trouves or not self._meme_organisme(trouves[uid], organism_id):
                refuses.append(uid)
        if refuses:
            logger.warning(f"Membres refusés (inexistants ou hors organisme {organism_id}) : {refuses}")
            raise HTTPException(
                status_code=404,
                detail=f"Utilisateur(s) introuvable(s) dans l'organisme du groupe : {', '.join(refuses)}",
            )
        return uniques

    def _verifier_organisme_de_creation(self, organism_id: str, current_user: UserDisplay | None) -> None:
        """
        Un Admin ne crée un groupe que dans son propre organisme (403 sinon).

        Le SuperAdmin crée dans n'importe quel organisme. Sans utilisateur (appel interne,
        par exemple depuis la route SuperAdmin des organismes), aucun contrôle n'est fait.
        """
        if current_user is None:
            return
        roles = current_user.roles or []
        if "SuperAdmin" in roles:
            return
        org_id = str(current_user.organism_id) if current_user.organism_id else None
        if not org_id or str(organism_id) != org_id:
            logger.warning(
                f"Création de groupe refusée : {current_user.email} n'appartient pas à l'organisme {organism_id}"
            )
            raise HTTPException(
                status_code=403,
                detail="Vous ne pouvez créer un groupe que dans votre propre organisme",
            )

    def _verifier_nom_disponible(self, organism_id, nom: str, exclure_id: ObjectId | None = None, session=None) -> None:
        """Refuse (409) un nom de groupe déjà pris dans l'organisme, sans tenir compte de la casse."""
        requete = {"organism_id": str(organism_id), "name": nom}
        if exclure_id is not None:
            requete["_id"] = {"$ne": exclure_id}
        if self.groups_col.find_one(requete, {"_id": 1}, collation={"locale": "fr", "strength": 2}, session=session):
            raise HTTPException(status_code=409, detail="Un groupe porte déjà ce nom dans cet organisme")

    def creer_groupe(self, group_data: GroupCreate, current_user: UserDisplay | None = None) -> GroupDisplay:
        """
        Crée un groupe avec prise en charge des transactions (avec repli).

        Validation :
        - un Admin ne peut créer un groupe que dans son propre organisme (403 sinon)
        - organism_id doit exister dans organismes_db

        TRANSACTION : enveloppé pour l'atomicité, repli sans transaction si le replica set est indisponible

        Args:
            group_data: modèle GroupCreate

        Returns:
            GroupDisplay avec l'ID du groupe créé
        """
        logger.info(f"Création du groupe : {group_data.name} pour l'organisme {group_data.organism_id}")

        self._verifier_organisme_de_creation(group_data.organism_id, current_user)
        nom = group_data.name.strip()

        def _executer_creation_groupe(session_obj=None):
            """Fonction interne pouvant s'exécuter avec ou sans transaction."""
            # Vérifie que l'organisme existe
            organism = self.db.organismes_db.find_one(
                {"_id": ObjectId(group_data.organism_id)},
                session=session_obj
            )
            if not organism:
                raise HTTPException(
                    status_code=404,
                    detail=f"Organisme '{group_data.organism_id}' introuvable"
                )

            self._verifier_nom_disponible(group_data.organism_id, nom, session=session_obj)

            # Crée le document du groupe
            group_doc = {
                "name": nom,
                "organism_id": group_data.organism_id,
                "membres": [],
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }

            result = self.groups_col.insert_one(group_doc, session=session_obj)
            group_doc["_id"] = str(result.inserted_id)

            logger.info(f"Groupe créé avec succès : {result.inserted_id}")
            return GroupDisplay(**group_doc)

        try:
            # Essaie d'abord avec une transaction
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _executer_creation_groupe(session_obj)
        except Exception as tx_error:
            # VOLONTAIRE : capture large des exceptions pour le schéma de repli de la transaction
            # Si la transaction échoue (ex. : pas de replica set), on réessaie sans transaction
            # On inspecte le message d'erreur pour déterminer s'il concerne la transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Échec de la transaction, nouvelle tentative sans transaction : {tx_error}")
                try:
                    return _executer_creation_groupe(None)
                except HTTPException:
                    raise
                except Exception:
                    # VOLONTAIRE : capture de toutes les exceptions du repli sans transaction
                    # Le détail reste dans les logs, il n'est pas renvoyé au client
                    logger.exception("Erreur lors de la création du groupe (sans transaction)")
                    raise HTTPException(status_code=500, detail="Échec de la création du groupe")
            else:
                # Relance l'exception s'il ne s'agit pas d'une erreur de transaction
                if isinstance(tx_error, HTTPException):
                    raise
                logger.exception("Erreur lors de la création du groupe")
                raise HTTPException(status_code=500, detail="Échec de la création du groupe")

    def obtenir_groupe(self, group_id: str, current_user: UserDisplay | None = None) -> GroupDisplay:
        """Récupère un groupe par son ID, avec vérification de visibilité selon le rôle.

Renvoie 404 si :
- Le groupe n'existe pas, OU
- Le groupe existe mais current_user n'a pas la permission de le voir

Cela évite toute fuite d'information (pas de distinction 403 / 404).
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe invalide")

        roles = current_user.roles or [] if current_user else []

        # Construit la requête de visibilité
        visibility_query = self._obtenir_requete_groupes_visibles(current_user)

        # Combine : ID du groupe + contraintes de visibilité
        query = self._construire_requete_id_perimetre(obj_id, visibility_query)

        logger.info(
            f"[obtenir_groupe] utilisateur={current_user.email if current_user else 'none'}, rôles={roles}, "
            f"group_id={group_id}"
        )

        group = self.groups_col.find_one(query)
        if not group:
            logger.info("  → Groupe introuvable ou non visible pour l'utilisateur")
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        logger.info("  → Groupe trouvé et visible")
        return GroupDisplay(**{**group, "_id": str(group["_id"])})

    def obtenir_tous_les_groupes(self, organism_id: str | None = None, current_user: UserDisplay | None = None) -> list[GroupDisplay]:
        """
        Récupère les groupes, avec filtrage optionnel par organisme et visibilité selon le rôle.

        Visibilité selon le rôle :
        - SuperAdmin : voit tous les groupes
        - Admin : ne voit que les groupes de son organisme (le paramètre organism_id est écrasé silencieusement)
        - Formé : ne voit que les groupes où il figure comme membre

        Args:
            organism_id: filtre par organization_id (optionnel, l'Admin l'écrase s'il diffère)
            current_user: UserDisplay pour le RBAC (filtrage de visibilité)

        Returns:
            Liste d'objets GroupDisplay (filtrés selon la visibilité + filtre d'organisme optionnel)
        """
        roles = current_user.roles or [] if current_user else []
        current_org = str(current_user.organism_id) if current_user and current_user.organism_id else None

        logger.info(
            f"[obtenir_tous_les_groupes] utilisateur={current_user.email if current_user else 'none'}, "
            f"rôles={roles}, organism_id demandé={organism_id}"
        )

        # SURCHARGE D'ORGANISME POUR L'ADMIN : même schéma que obtenir_formateurs_par_organisme
        if current_user and "Admin" in roles and "SuperAdmin" not in roles:
            if organism_id and organism_id != current_org:
                logger.warning(
                    f"  Admin {current_user.email} a tenté d'accéder à un autre organisme {organism_id}, "
                    f"utilisation de son propre organisme {current_org}"
                )
            organism_id = current_org

        # Construit la requête de visibilité
        visibility_query = self._obtenir_requete_groupes_visibles(current_user)

        # Combine les filtres
        query = {}
        if organism_id:
            query["organism_id"] = organism_id
        query.update(visibility_query)  # Ajoute les contraintes de visibilité

        logger.debug(f"  → Requête finale : {query}")

        groups = list(self.groups_col.find(query))
        result = []
        for g in groups:
            try:
                # S'assure que tous les champs requis sont présents
                if 'name' not in g:
                    logger.warning(f"Groupe {g.get('_id')} ignoré : champ 'name' manquant")
                    continue
                result.append(GroupDisplay(**{**g, "_id": str(g["_id"])}))
            except Exception as e:  # noqa: BLE001
                logger.error(f"Erreur lors du traitement du groupe {g.get('_id')} : {e!s}")
                continue
        logger.info(f"  → {len(result)} groupe(s) renvoyé(s)")
        return result

    def mettre_a_jour_groupe(self, group_id: str, update_data: GroupUpdate, current_user: UserDisplay | None = None) -> GroupDisplay:
        """
        Met à jour les champs d'un groupe (immuable : organism_id).

        Met à jour : name, membres

        Contrôle d'accès : même portée que obtenir_groupe (SuperAdmin : tout groupe,
        Admin : son organisme, Formateur : groupes liés à ses sessions). Les groupes
        hors portée renvoient 404, conformément à la convention de non-fuite du domaine des groupes.

        TRANSACTION : enveloppé pour l'atomicité, avec repli

        Args:
            group_id: ID MongoDB du groupe
            update_data: modèle GroupUpdate avec champs optionnels
            current_user: UserDisplay pour la portée RBAC

        Returns:
            GroupDisplay mis à jour
        """
        logger.info(f"Mise à jour du groupe : {group_id}")

        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe invalide")

        visibility_query = self._obtenir_requete_groupes_visibles(current_user)
        scoped_query = self._construire_requete_id_perimetre(obj_id, visibility_query)

        # Construit le dict de mise à jour avec uniquement les champs fournis
        update_dict = {}
        if update_data.name is not None or update_data.membres is not None:
            # Le groupe doit être visible : son organisme sert aux contrôles du nom et des membres
            groupe_existant = self.groups_col.find_one(scoped_query, {"organism_id": 1})
            if not groupe_existant:
                raise HTTPException(status_code=404, detail="Groupe introuvable")
        if update_data.name is not None:
            nom = update_data.name.strip()
            self._verifier_nom_disponible(groupe_existant.get("organism_id"), nom, exclure_id=obj_id)
            update_dict["name"] = nom
        if update_data.membres is not None:
            update_dict["membres"] = self._valider_membres(groupe_existant.get("organism_id"), update_data.membres)

        if not update_dict:
            # Aucun champ à mettre à jour
            group = self.groups_col.find_one(scoped_query)
            if not group:
                raise HTTPException(status_code=404, detail="Groupe introuvable")
            return GroupDisplay(**{**group, "_id": str(group["_id"])})

        update_dict["updated_at"] = datetime.now(timezone.utc)

        def _executer_mise_a_jour_groupe(session_obj=None):
            """Fonction interne pouvant s'exécuter avec ou sans transaction."""
            result = self.groups_col.find_one_and_update(
                scoped_query,
                {"$set": update_dict},
                return_document=True,
                session=session_obj
            )

            if not result:
                raise HTTPException(status_code=404, detail="Groupe introuvable")

            logger.info(f"Groupe mis à jour : {group_id}")
            return GroupDisplay(**{**result, "_id": str(result["_id"])})

        try:
            # Essaie d'abord avec une transaction
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _executer_mise_a_jour_groupe(session_obj)
        except Exception as tx_error:
            # VOLONTAIRE : capture large des exceptions pour le schéma de repli de la transaction
            # Si la transaction échoue (ex. : pas de replica set), on réessaie sans transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Échec de la transaction, nouvelle tentative sans transaction : {tx_error}")
                return _executer_mise_a_jour_groupe()
            raise

    def _verifier_groupe_sans_session(self, group_obj_id: ObjectId) -> None:
        """
        Refuse (409) la suppression d'un groupe encore référencé par des sessions.

        Supprimer le groupe laisserait des sessions orphelines (plus de membres, plus de droits
        sur les modèles). Il faut d'abord supprimer ou réaffecter ces sessions.
        """
        nombre = self.db.sessions_db.count_documents({"group_id": {"$in": [str(group_obj_id), group_obj_id]}})
        if nombre:
            logger.warning(f"Suppression du groupe {group_obj_id} refusée : {nombre} session(s) le référencent")
            raise HTTPException(
                status_code=409,
                detail=f"Suppression impossible : ce groupe est utilisé par {nombre} session(s). Supprimez-les d'abord.",
            )

    def resume_pour_audit(self, group_id: str) -> tuple[str | None, str | None]:
        """Nom et organisme d'un groupe, pour la trace d'audit d'une suppression (sans contrôle de droits)."""
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            return None, None
        groupe = self.groups_col.find_one({"_id": obj_id}, {"name": 1, "organism_id": 1})
        if not groupe:
            return None, None
        org_id = groupe.get("organism_id")
        return groupe.get("name"), str(org_id) if org_id else None

    def supprimer_groupe(self, group_id: str, current_user: UserDisplay | None = None) -> dict:
        """
        Supprime un groupe par son ID.

        Contrôle d'accès : même portée que obtenir_groupe. Un groupe hors de la portée de
        current_user est signalé comme 404, sans révéler s'il existe.
        Refusé (409) tant que des sessions référencent le groupe.

        Args:
            group_id: ID MongoDB du groupe
            current_user: UserDisplay pour la portée RBAC

        Returns:
            Dict de confirmation
        """
        logger.info(f"Suppression du groupe : {group_id}")

        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe invalide")

        visibility_query = self._obtenir_requete_groupes_visibles(current_user)
        scoped_query = self._construire_requete_id_perimetre(obj_id, visibility_query)

        # Le groupe doit être visible (404 sinon) puis ne plus servir à aucune session (409 sinon)
        if not self.groups_col.find_one(scoped_query, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Groupe introuvable")
        self._verifier_groupe_sans_session(obj_id)

        # Une seule écriture : atomique sans transaction
        result = self.groups_col.delete_one(scoped_query)
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        logger.info(f"Groupe supprimé : {group_id}")
        return {"message": f"Groupe {group_id} supprimé avec succès"}

    # GESTION DES MEMBRES

    def ajouter_membre(self, group_id: str, user_id: str, current_user: UserDisplay | None = None) -> GroupDisplay:
        """
        Ajoute un utilisateur à un groupe.

        VALIDATION :
        - group_id doit exister et être dans la portée de current_user
        - user_id doit exister dans users_db
        - Évite les doublons : un utilisateur déjà dans le groupe renvoie une réponse idempotente

        Contrôle d'accès : même portée que obtenir_groupe (SuperAdmin : tout groupe, Admin :
        son organisme, Formateur : groupes liés à ses sessions).

        Args:
            group_id: ID MongoDB du groupe
            user_id: ID MongoDB de l'utilisateur (chaîne ou ObjectId)
            current_user: UserDisplay pour la portée RBAC

        Returns:
            GroupDisplay mis à jour
        """
        logger.info(f"Ajout du membre {user_id} au groupe {group_id}")

        try:
            group_obj_id = ObjectId(group_id)
            user_obj_id = ObjectId(user_id) if isinstance(user_id, str) else user_id
            user_id_str = str(user_obj_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe ou d'utilisateur invalide")

        visibility_query = self._obtenir_requete_groupes_visibles(current_user)
        scoped_query = self._construire_requete_id_perimetre(group_obj_id, visibility_query)

        # Le groupe doit exister et être dans la portée de current_user
        group = self.groups_col.find_one(scoped_query)
        if not group:
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        # Un utilisateur d'un autre organisme est traité comme introuvable (pas de fuite)
        user = self.users_col.find_one({"_id": user_obj_id})
        if not user or not self._meme_organisme(user, group.get("organism_id")):
            raise HTTPException(status_code=404, detail=f"Utilisateur '{user_id}' introuvable")

        # $addToSet est atomique et idempotent : un membre déjà présent n'est pas ajouté deux fois
        result = self.groups_col.find_one_and_update(
            scoped_query,
            {"$addToSet": {"membres": user_id_str}, "$set": {"updated_at": datetime.now(timezone.utc)}},
            return_document=True,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        logger.info(f"Membre ajouté au groupe : {user_id} -> {group_id}")
        return GroupDisplay(**{**result, "_id": str(result["_id"])})

    def retirer_membre(self, group_id: str, user_id: str, current_user: UserDisplay | None = None) -> GroupDisplay:
        """
        Retire un utilisateur d'un groupe.

        Idempotence : si l'utilisateur n'est pas dans le groupe, renvoie l'état actuel du groupe.

        Contrôle d'accès : même portée que obtenir_groupe.

        Args:
            group_id: ID MongoDB du groupe
            user_id: ID MongoDB de l'utilisateur (chaîne ou ObjectId)
            current_user: UserDisplay pour la portée RBAC

        Returns:
            GroupDisplay mis à jour
        """
        logger.info(f"Retrait du membre {user_id} du groupe {group_id}")

        try:
            group_obj_id = ObjectId(group_id)
            user_obj_id = ObjectId(user_id) if isinstance(user_id, str) else user_id
            user_id_str = str(user_obj_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe ou d'utilisateur invalide")

        visibility_query = self._obtenir_requete_groupes_visibles(current_user)
        scoped_query = self._construire_requete_id_perimetre(group_obj_id, visibility_query)

        result = self.groups_col.find_one_and_update(
            scoped_query,
            {"$pull": {"membres": user_id_str}, "$set": {"updated_at": datetime.now(timezone.utc)}},
            return_document=True,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        logger.info(f"Membre retiré du groupe : {user_id} <- {group_id}")
        return GroupDisplay(**{**result, "_id": str(result["_id"])})

    def obtenir_membres(self, group_id: str, current_user: UserDisplay | None = None) -> dict:
        """
        Récupère tous les membres d'un groupe, avec vérification de visibilité selon le rôle.

        Renvoie les ID des membres sous forme de chaînes.

        Renvoie 404 si :
        - Le groupe n'existe pas, OU
        - Le groupe existe mais current_user n'a pas la permission de le voir

        Args:
            group_id: ID MongoDB du groupe
            current_user: UserDisplay pour le RBAC

        Returns:
            Dict avec group_id et la liste membres
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe invalide")

        roles = current_user.roles or [] if current_user else []

        # Construit la requête de visibilité
        visibility_query = self._obtenir_requete_groupes_visibles(current_user)

        # Requête combinée : ID du groupe + visibilité
        query = self._construire_requete_id_perimetre(obj_id, visibility_query)

        logger.info(
            f"[obtenir_membres] utilisateur={current_user.email if current_user else 'none'}, rôles={roles}, "
            f"group_id={group_id}"
        )

        group = self.groups_col.find_one(query, {"membres": 1})
        if not group:
            logger.info("  → Groupe introuvable ou non visible pour l'utilisateur")
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        logger.info("  → Groupe trouvé et visible")
        return {
            "group_id": str(obj_id),
            "membres": group.get("membres", [])
        }

    def lister_membres(self, group_id: str, current_user: UserDisplay | None = None) -> list[dict]:
        """
        Récupère tous les membres d'un groupe avec les détails des utilisateurs et la vérification de visibilité selon le rôle.

        Renvoie la liste des documents utilisateur (champs minimaux).

        Renvoie 404 si :
        - Le groupe n'existe pas, OU
        - Le groupe existe mais current_user n'a pas la permission de le voir

        Args:
            group_id: ID MongoDB du groupe
            current_user: UserDisplay pour le RBAC

        Returns:
            Liste d'objets utilisateur avec les champs _id, email, name
        """
        try:
            obj_id = ObjectId(group_id)
        except (InvalidId, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de groupe invalide")

        roles = current_user.roles or [] if current_user else []

        # Construit la requête de visibilité
        visibility_query = self._obtenir_requete_groupes_visibles(current_user)

        # Requête combinée : ID du groupe + visibilité
        query = self._construire_requete_id_perimetre(obj_id, visibility_query)

        logger.info(
            f"[lister_membres] utilisateur={current_user.email if current_user else 'none'}, rôles={roles}, "
            f"group_id={group_id}"
        )

        group = self.groups_col.find_one(query, {"membres": 1})
        if not group:
            logger.info("  → Groupe introuvable ou non visible pour l'utilisateur")
            raise HTTPException(status_code=404, detail="Groupe introuvable")

        logger.info("  → Groupe trouvé et visible")
        membre_ids = group.get("membres", [])
        if not membre_ids:
            return []

        # Convertit les ID chaîne en ObjectId pour la requête
        try:
            obj_ids = []
            for mid in membre_ids:
                obj_ids.append(ObjectId(mid))
        except (InvalidId, TypeError):
            logger.warning(f"ID utilisateur invalide dans le groupe {group_id} : {membre_ids}")
            return []

        # Récupère les détails des utilisateurs
        users = list(self.users_col.find(
            {"_id": {"$in": obj_ids}},
            {"_id": 1, "email": 1, "nom": 1, "prenom": 1, "roles": 1}
        ))

        result = []
        for u in users:
            result.append({
                "id": str(u["_id"]),
                "email": u.get("email"),
                "name": f"{(u.get('prenom') or '')} {(u.get('nom') or '')}".strip() or u.get("email", "Unknown"),
                "roles": u.get("roles", [])
            })
        return result
